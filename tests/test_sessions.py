from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from clockbar.book.audit import audit
from clockbar.clock.contracts import CalibrationRequest
from clockbar.workload import sessions

ROOT = Path(__file__).resolve().parents[1]


def exchange(*commands):
    encoded = ''.join(json.dumps(line)+'\n' for line in commands).encode('utf-8')
    returned = subprocess.check_output([sys.executable,'-B','cli.py'],cwd=ROOT,input=encoded)
    return [json.loads(line) for line in returned.splitlines()]


def regular(name,code=3,begin=2,end=5):
    return {'op':'calibrate','id':name,'codes':[code,code],
            'anchors':[[tick,tick*code,tick*code] for tick in range(begin,end+1)]}


class TestCalibrationSessions(unittest.TestCase):
    def test_stable_outputs_after_second_different_calibration(self):
        query = {'op':'read','id':'first'}
        frames = exchange(regular('first',9),query,regular('later',3),{'op':'read','id':'later'},query)
        self.assertEqual(frames[1],frames[4])
        self.assertNotEqual(frames[1]['code'],frames[3]['code'])
        self.assertEqual(frames[1]['certified'],frames[3]['certified'])
        self.assertEqual(frames[4]['anchors'],4)

    def test_published_book_does_not_silently_replace_older_session_at_capacity(self):
        commands = [regular(f'run{i:03}',3,1,2) for i in range(512)]
        replies = exchange(*commands,regular('overflow'),{'op':'read','id':'run000'},
                           {'op':'project','id':'run511','tick':2})
        self.assertEqual(replies[511],{'calibrated':'run511'})
        self.assertIn('full',replies[512]['error'])
        self.assertEqual(replies[513]['code'],3)
        self.assertEqual(replies[514]['time'],6)

    def test_ordinary_cli_replays_after_export_and_restore(self):
        cal = regular('original',7)
        queries = ({'op':'read','id':'original'},{'op':'project_trace','id':'original','ticks':[1,2,3,5,6]},
                   {'op':'trace_summary','id':'original','ticks':[1,2,3,5,6]})
        _,saved,*first = exchange(cal,{'op':'export','id':'original'},*queries)
        _,*again = exchange({'op':'restore','id':'original','checkpoint':saved['checkpoint']},*queries)
        self.assertEqual(first,again)
        self.assertEqual(first[1]['trace'],[[1,None],[2,14],[3,21],[5,35],[6,None]])
        self.assertEqual(first[2]['segments'][0]['stop_index'],4)

    def test_catalog_order_repeats_independent_and_cached_sources(self):
        count = 28
        seed = 949
        normal = list(sessions(count,16,1,seed,False))
        named = list(sessions(count,16,1,seed,True))
        self.assertEqual(normal[0]['anchors'],named[0]['anchors'])
        self.assertEqual(exchange(*normal),exchange(*named)[1:-1])
        self.assertEqual(named[-1]['op'],'remove_catalog')
        self.assertEqual(len(normal[0]['anchors']),count)

    def test_generator_executes_through_the_published_input_protocol(self):
        with TemporaryDirectory() as path:
            source = Path(path)/'real.jsonl'
            subprocess.check_call([sys.executable,'-B','-m','clockbar.workload',str(source),
                                   '--anchors','25','--codes','30','--rounds','3'],cwd=ROOT)
            with source.open('rb') as commands:
                output = subprocess.check_output([sys.executable,'-B','cli.py'],cwd=ROOT,stdin=commands)
            frames = [json.loads(line) for line in output.splitlines()]
            for raw in source.read_text().splitlines()[0::3]:
                record = json.loads(raw)
                request = CalibrationRequest.decode(record)
                self.assertEqual(len(request.anchors),25)
                self.assertEqual(request.codes.last,30)
                self.assertIsNotNone(request.probe)
        self.assertEqual(len(frames),9)
        self.assertEqual(frames[0],{'calibrated':'cal-000'})
        self.assertEqual(frames[-1]['id'],'cal-002')
        self.assertEqual(audit(StringIO(output.decode('utf-8')))['issues'],[])

    def test_invalid_generated_budget_has_no_partial_file(self):
        with TemporaryDirectory() as path:
            destination = Path(path)/'invalid.jsonl'
            command = [sys.executable,'-B','-m','clockbar.workload',str(destination),'--codes','65537']
            outcome = subprocess.run(command,cwd=ROOT,capture_output=True,text=True,check=False)
            self.assertEqual(outcome.returncode,2)
            self.assertIn('codes',outcome.stderr)
            self.assertFalse(destination.exists())

    def test_transcript_audit_real_command_flags_only_the_changed_projection(self):
        replies = exchange(regular('manual',11),{'op':'read','id':'manual'},
                           {'op':'project','id':'manual','tick':4})
        with TemporaryDirectory() as path:
            logfile=Path(path)/'output.jsonl'
            command=[sys.executable,'-B','-m','clockbar.book.audit',str(logfile)]
            logfile.write_text(''.join(json.dumps(r)+'\n' for r in replies),encoding='utf-8')
            passed=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,check=False)
            replies[-1]['time']+=1
            logfile.write_text(''.join(json.dumps(r)+'\n' for r in replies),encoding='utf-8')
            failed=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,check=False)
        self.assertEqual(passed.returncode,0)
        self.assertEqual(failed.returncode,1)
        self.assertEqual(json.loads(failed.stdout)['issues'],[{'line':3,'id':'manual',
                              'issue':'projection disagrees with certified interval'}])
