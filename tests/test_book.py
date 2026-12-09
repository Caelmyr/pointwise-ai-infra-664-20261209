from io import StringIO
import json
import unittest

from clockbar.book import BookError, Checkpoint, ClockBook, record_id
from clockbar.book.audit import audit
from clockbar.certification.contracts import Certificate, Span


def log(*records):
    return audit(StringIO('\n'.join(json.dumps(item) for item in records)))


class TestBook(unittest.TestCase):
    def test_exhausted_book_keeps_old_work(self):
        book = ClockBook(capacity=1)
        cert = Certificate(4,2,Span(7,11),Span(7,11))
        book.save('well',cert)
        with self.assertRaisesRegex(BookError,'full'):
            book.save('later',cert)
        self.assertEqual(book.find('well').project(8),{'id':'well','tick':8,'time':32})
        with self.assertRaisesRegex(BookError,'not found'):
            book.find('later')

    def test_duplicate_id_cannot_replace_prior_certificate(self):
        book = ClockBook()
        old = Certificate(4,2,Span(7,11),Span(7,11))
        book.save('repeat',old)
        with self.assertRaisesRegex(BookError,'already calibrated'):
            book.save('repeat',Certificate(4,1,Span(30,30),Span(29,30)))
        self.assertIs(book.find('repeat').certificate,old)

    def test_checkpoint_round_trip_keeps_offered_and_certified_subsets(self):
        cert = Certificate(5,2,Span(3,5),Span(2,8))
        payload = Checkpoint(cert).to_wire()
        self.assertEqual(payload['offered'],[2,8])
        self.assertEqual(payload['certified'],[3,5])
        self.assertEqual(Checkpoint.decode(payload).certificate,cert)

    # TRAP-54
    def test_reverse_checkpoint_span_is_rejected(self):
        checkpoint = {'schema':1,'code':1,'anchors':2,'offered':[1,5],'certified':[5,2]}
        with self.assertRaisesRegex(ValueError,'certified'):
            Checkpoint.decode(checkpoint)

    def test_checkpoint_rejects_impossible_span_or_count(self):
        checkpoint = {'schema':1,'code':1,'anchors':2,'offered':[2,5],'certified':[2,5]}
        failures = ({'schema':True},{'anchors':1},{'anchors':5},{'anchors':0},
                    {'offered':[3,5]},{'offered':None},{'certified':None},{'code':0})
        for invalid in failures:
            with self.subTest(fields=invalid):
                with self.assertRaises(ValueError):
                    Checkpoint.decode({**checkpoint,**invalid})

    def test_book_name_requires_ascii_alphanumeric_start(self):
        for val in ('','-lead','a.b',None,'引','x'*65,'a\nb'):
            with self.subTest(value=val):
                with self.assertRaises(BookError):
                    record_id(val)
        self.assertEqual(record_id('A9-valid_0'),'A9-valid_0')

    def test_audit_reads_projection_before_certificate(self):
        result = log({'id':'one','tick':8,'time':16},{'id':'one','code':2,'anchors':2,'certified':[7,9]})
        self.assertEqual(result,{'certificates':1,'projections':1,'issues':[]})

    def test_audit_reports_invalid_trace_values_and_wrong_time(self):
        cert = {'id':'one','code':2,'anchors':2,'certified':[7,9]}
        result = log(cert,{'id':'one','trace':[[5,10],[9,18]]},{'id':'one','trace':[[False,1]]})
        self.assertEqual(result['projections'],2)
        self.assertEqual(sorted(i['line'] for i in result['issues']),[2,3])

    def test_audit_reports_changed_readback_and_lost_certificate(self):
        old = {'id':'one','code':2,'anchors':2,'certified':[7,9]}
        result = log(old,{**old,'code':3},{'id':'missing','tick':4,'time':None})
        self.assertEqual(result['certificates'],1)
        self.assertEqual([i['line'] for i in result['issues']],[2,3])
