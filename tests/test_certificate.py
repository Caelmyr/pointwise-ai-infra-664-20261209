import unittest

from clockbar.certification import TraceTicks, describe_trace, project_trace
from clockbar.certification.contracts import Certificate, Span
from clockbar.clock.contracts import Anchor, ClockError, MAX_TIME
from clockbar.clock.fit import Fit


class TestCertificate(unittest.TestCase):
    def test_report_carries_only_the_fit_span_and_count(self):
        offered = (Anchor(8,12,80),Anchor(2,2,28),Anchor(6,7,70),Anchor(7,10,75))
        confirmed = (offered[0],offered[3],offered[2])
        cert = Certificate.from_fit(Fit(8,confirmed,offered))
        self.assertEqual(cert.report(),{'code':8,'anchors':3,'certified':[6,8]})
        self.assertEqual(cert.offered, Span(2,8))

    def test_projection_uses_the_actual_support_not_the_input_span(self):
        cert = Certificate(10,3,Span(1,3),Span(1,4))
        self.assertEqual(cert.project(4).to_wire(),{'tick':4,'time':None})
        self.assertEqual(cert.report()['certified'],cert.certified.to_wire())
        restored = Certificate(10,3,Span(1,3),Span(1,4))
        self.assertEqual(restored.project(4).time,None)
        self.assertEqual(Certificate(10,0,None,Span(1,4)).project(2).time,None)

    def test_certified_endpoints_project_inclusive(self):
        cert = Certificate(9,2,Span(10,30),Span(10,30))
        for tick,time in ((9,None),(10,90),(20,180),(30,270),(31,None)):
            with self.subTest(tick=tick):
                self.assertEqual(cert.project(tick).to_wire(),{'tick':tick,'time':time})

    def test_single_reference_projects_at_its_own_tick(self):
        cert = Certificate(3,1,Span(9,9),Span(9,9))
        self.assertEqual(cert.project(9).time,27)
        self.assertIsNone(cert.project(8).time)
        self.assertIsNone(cert.project(10).time)

    def test_empty_spans_have_no_projection(self):
        cert = Certificate(6,0,None,None)
        self.assertIsNone(cert.report()['certified'])
        self.assertIsNone(cert.project(6).time)
        self.assertEqual(describe_trace(cert,TraceTicks((3,9))),{'length':2,'segments':[]})

    def test_projection_of_largest_usable_tick_keeps_an_integer(self):
        limit = MAX_TIME//11
        cert = Certificate(11,2,Span(2,limit),Span(2,limit))
        self.assertEqual(cert.project(limit).time,limit*11)
        self.assertIsNone(cert.project(limit+1).time)

    # TRAP-12
    def test_trace_preserves_repeated_ticks(self):
        cert = Certificate(8,2,Span(2,9),Span(2,9))
        ticks = TraceTicks.decode([9,1,7,9,3,1])
        delivery = project_trace(cert,ticks).to_wire()
        self.assertEqual(delivery['trace'],[[9,72],[1,None],[7,56],[9,72],[3,24],[1,None]])
        self.assertEqual(delivery['projected'],4)

    def test_trace_reports_first_and_last_projectable_input_position(self):
        cert = Certificate(8,2,Span(2,9),Span(2,9))
        cases = [([1,3,1,9,11],(1,3)),([11,1,9],(2,2)),([1,12],(None,None)),([],(None,None))]
        for ticks, expected in cases:
            with self.subTest(ticks=ticks):
                result = project_trace(cert,TraceTicks.decode(ticks)).to_wire()
                self.assertEqual((result['first_available'],result['last_available']),expected)
                self.assertEqual(result['projected'],sum(pair[1] is not None for pair in result['trace']))

    def test_trace_summary_uses_input_order_and_coverage_breaks(self):
        cert = Certificate(8,2,Span(2,9),Span(2,9))
        ticks = TraceTicks.decode([9,1,7,9,3,1,4])
        expected = [{'first_index':0,'stop_index':1,'first_time':72,'last_time':72},
                    {'first_index':2,'stop_index':5,'first_time':56,'last_time':24},
                    {'first_index':6,'stop_index':7,'first_time':32,'last_time':32}]
        self.assertEqual(describe_trace(cert,ticks),{'length':7,'segments':expected})

    def test_oversize_and_nonnumeric_trace_rejected(self):
        for value in (True,[],[1,0],[1,True],[MAX_TIME+1],[1]*16385):
            if value==[]:
                self.assertEqual(TraceTicks.decode(value), TraceTicks(()))
                continue
            with self.subTest(size=len(value) if isinstance(value,list) else 0):
                with self.assertRaises(ClockError):
                    TraceTicks.decode(value)
