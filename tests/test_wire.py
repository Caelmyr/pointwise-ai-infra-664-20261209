from io import BytesIO, StringIO
import json
from pathlib import Path
import subprocess
import sys
import unittest

from clockbar.book import ClockBook
from clockbar.wire.client import ClockClient, MAX_REPLY
from clockbar.wire.contracts import MAX_INPUT, WireError, incoming, parse
from clockbar.wire.service import Workbench, run


def calibration(name='first',**extra):
    return {'op':'calibrate','id':name,'codes':[9,11],'anchors':[[2,20,20],[3,30,30],[4,40,40]],**extra}


def encode(*lines):
    return ''.join(json.dumps(line)+'\n' for line in lines).encode('utf-8')


def call(*commands,service=None):
    output = StringIO()
    run(BytesIO(encode(*commands)),output,service)
    return [json.loads(line) for line in output.getvalue().splitlines()]


class TestWire(unittest.TestCase):
    # TRAP-47
    def test_oversize_frame_recovers(self):
        encoded = encode(calibration())
        over, fine = incoming(BytesIO(b' ' * MAX_INPUT + b'\n' + encoded))
        self.assertIsNone(over)
        self.assertEqual(parse(fine).name,'first')

    def test_final_frame_and_blank_lines_are_parsed(self):
        request = encode(calibration()).rstrip(b'\n')
        self.assertEqual(list(incoming(BytesIO(b' \n\n'+request))),[request])
        reply = StringIO()
        run(BytesIO(request),reply)
        self.assertEqual(json.loads(reply.getvalue()),{'calibrated':'first'})

    def test_bad_line_and_ambiguous_json_do_not_claim_an_id(self):
        invalid = (b'{"op":"calibrate","id":"first","id":"second"}',b'\xff',
                   b'{"op":"project","id":"first","tick":NaN}', b'0', b'[]', b'{"op":"??","id":"first"}')
        for line in invalid:
            with self.subTest(line=line):
                with self.assertRaises(WireError):
                    parse(line)
        output = StringIO()
        run(BytesIO(b'\n'.join(invalid)+b'\n'+encode(calibration())),output)
        results = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertTrue(all('error' in frame for frame in results[:-1]))
        self.assertEqual(results[-1],{'calibrated':'first'})

    def test_reference_source_lifecycle_preserves_actual_certificate(self):
        source = {'op':'load_catalog','id':'comparison','anchors':[[2,20,20],[4,40,40]]}
        cal = {'op':'calibrate','id':'first','codes':[9,11],'catalog':'comparison'}
        read = {'op':'read','id':'first'}
        results = call(source,cal,read,{'op':'remove_catalog','id':'comparison'},read,{**cal,'id':'second'})
        self.assertEqual(results[0],{'catalog':'comparison','anchors':2})
        self.assertEqual(results[1],{'calibrated':'first'})
        self.assertEqual(results[2],results[4])
        self.assertIn('not found',results[-1]['error'])

    def test_catalog_and_inline_source_cannot_both_be_selected(self):
        bad,good = call(calibration(catalog='other'),calibration())
        self.assertIn('exactly one',bad['error'])
        self.assertEqual(good,{'calibrated':'first'})

    def test_checkpoint_restores_actual_record_in_a_fresh_service(self):
        first, exported = call(calibration(),{'op':'export','id':'first'})
        checkpoint = exported['checkpoint']
        self.assertEqual(first,{'calibrated':'first'})
        recovered = call({'op':'restore','id':'restored','checkpoint':checkpoint},
                         {'op':'read','id':'restored'},{'op':'project','id':'restored','tick':3})
        self.assertEqual(recovered[0],{'restored':'restored'})
        self.assertEqual(recovered[1]['certified'],[2,4])
        self.assertEqual(recovered[2],{'id':'restored','tick':3,'time':30})

    def test_invalid_restore_then_correct_input_can_use_identical_name(self):
        _, exported = call(calibration(),{'op':'export','id':'first'})
        wrong = {**exported['checkpoint'],'anchors':0}
        bad,good,read = call({'op':'restore','id':'peer','checkpoint':wrong},
                             {'op':'restore','id':'peer','checkpoint':exported['checkpoint']},{'op':'read','id':'peer'})
        self.assertIn('disagrees',bad['error'])
        self.assertEqual(good,{'restored':'peer'})
        self.assertEqual(read['anchors'],3)

    def test_capacity_error_still_allows_reading_original_state(self):
        service = Workbench(book=ClockBook(capacity=1))
        saved,full,read = call(calibration(),calibration('other'),{'op':'read','id':'first'},service=service)
        self.assertEqual(saved,{'calibrated':'first'})
        self.assertIn('full',full['error'])
        self.assertEqual(read['certified'],[2,4])

    def test_trace_and_summary_route_share_the_same_registered_certificate(self):
        query = {'op':'project_trace','id':'first','ticks':[1,2,3,6,4,2]}
        _,trace,groups = call(calibration(),query,{**query,'op':'trace_summary'})
        self.assertEqual(trace['trace'],[[1,None],[2,20],[3,30],[6,None],[4,40],[2,20]])
        self.assertEqual(trace['projected'],4)
        self.assertEqual(groups['length'],6)
        self.assertEqual([(v['first_index'],v['stop_index']) for v in groups['segments']],[(1,3),(4,6)])

    def test_clock_client_sends_normal_framing_and_reads_echo(self):
        sent = BytesIO()
        replies = BytesIO(encode({'calibrated':'test'},{'id':'test','code':3,'certified':[2,4]},
                                 {'id':'test','tick':4,'time':12}))
        client = ClockClient(sent,replies)
        self.assertEqual(client.calibrate('test',[1,5],[[2,6,6]],4),{'calibrated':'test'})
        self.assertEqual(client.read('test')['code'],3)
        self.assertEqual(client.project('test',4),12)
        observations=[json.loads(line) for line in sent.getvalue().splitlines()]
        self.assertEqual([row['op'] for row in observations],['calibrate','read','project'])
        self.assertEqual(observations[0]['probe'],4)

    def test_client_detects_missing_reply_and_wrong_echo(self):
        client = ClockClient(BytesIO(),BytesIO())
        with self.assertRaises(EOFError):
            client.project('x',5)
        for wrong in ({'id':'else','tick':1,'time':1},{'id':'x','tick':2,'time':1},{'error':'missing'}):
            with self.subTest(wrong=wrong):
                with self.assertRaises(WireError):
                    ClockClient(BytesIO(),BytesIO(encode(wrong))).project('x',1)

    def test_client_bounds_responses_and_rejects_bad_shapes(self):
        for line in (b' '*(MAX_REPLY+1),b'{}\xff',b'[]\n'):
            with self.subTest(length=len(line)):
                with self.assertRaises(WireError):
                    ClockClient(BytesIO(),BytesIO(line)).exchange({'op':'read','id':'x'})

    def test_process_returns_numerical_readback_through_ordinary_cli(self):
        root = Path(__file__).resolve().parents[1]
        source = encode(calibration(),{'op':'read','id':'first'},{'op':'project','id':'first','tick':4})
        reply = subprocess.check_output([sys.executable,'-B','cli.py'],cwd=root,input=source)
        lines = [json.loads(line) for line in reply.splitlines()]
        self.assertEqual(lines[1],{'id':'first','code':10,'anchors':3,'certified':[2,4]})
        self.assertEqual(lines[2],{'id':'first','tick':4,'time':40})
