import unittest

from clockbar.clock import AnchorCatalog, CatalogShelf, ClockFit
from clockbar.clock.contracts import Anchor, CalibrationRequest, ClockError, CodeRange, MAX_TIME


def request(codes=(9,11), anchors=None, probe=None):
    points = [[6,58,60],[8,80,82],[3,30,34]] if anchors is None else anchors
    return CalibrationRequest.decode({'codes':list(codes),'anchors':points,'probe':probe})


class TestClock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fit = ClockFit()

    # TRAP-38
    def test_equal_time_is_supported(self):
        points = [[3,30,30],[1,10,10],[2,20,20]]
        result = self.fit.fit(request(anchors=points))
        self.assertEqual(result.code,10)
        self.assertEqual(result.observed,(Anchor(3,30,30),Anchor(1,10,10),Anchor(2,20,20)))

    def test_source_order_is_independent_from_candidate_winner(self):
        values = [[1,4,5],[2,7,8],[3,12,14],[7,20,21]]
        straight = self.fit.fit(request(codes=(3,6),anchors=values))
        reverse = self.fit.fit(request(codes=(3,6),anchors=list(reversed(values))))
        self.assertEqual(straight.code,4)
        self.assertCountEqual(straight.observed, reverse.observed)
        self.assertEqual(reverse.source[0].tick,7)

    def test_tick_times_code_is_exact_at_the_float_rounding_edge(self):
        # 9007199254740993 = 2^53 + 1 is not representable as a double.  The
        # exact product lies just above the allowed interval, while both
        # products round to 2^53 in floating point.
        points = [[9007199254740993,9007199254740992,9007199254740992]]
        result = self.fit.fit(request(codes=(1,1),anchors=points))
        self.assertEqual(result.code,1)
        self.assertEqual(result.observed,())
        exact = [[9007199254740993,9007199254740993,9007199254740993]]
        supported = self.fit.fit(request(codes=(1,1),anchors=exact))
        self.assertEqual(supported.observed,(Anchor(9007199254740993,9007199254740993,9007199254740993),))

    def test_tied_support_keeps_the_calibration_usable_for_the_probe(self):
        # Ticks 1 and 2 each make one code special: codes 2..4 support tick 1
        # (product 2..4) and code 5 supports tick 2 (product 10).  All five
        # codes support exactly one reference, so only the probe can decide.
        evidence = [[1,1,4],[2,9,10]]
        for probe,code in ((None,2),(1,2),(2,5),(3,2),(9,2)):
            with self.subTest(probe=probe):
                result = self.fit.fit(request(codes=(2,5),anchors=evidence,probe=probe))
                self.assertEqual(result.code,code)
                self.assertEqual(len(result.observed),1)
        preferred = self.fit.fit(request(codes=(2,5),anchors=evidence,probe=2))
        self.assertEqual(preferred.observed,(Anchor(2,9,10),))

    def test_tied_support_without_probe_keeps_the_first_code(self):
        empty = self.fit.fit(request(codes=(4,6),anchors=[[1,7,9]]))
        self.assertEqual(empty.code,4)
        self.assertEqual(empty.observed,())

    def test_empty_and_incompatible_evidence_can_be_read(self):
        empty = self.fit.fit(request(anchors=[]))
        self.assertEqual((empty.code,empty.observed,empty.source),(9,(),()))
        incompatible = self.fit.fit(request(anchors=[[2,2,3]]))
        self.assertEqual(incompatible.code,9)
        self.assertEqual(incompatible.observed,())
        self.assertEqual(incompatible.source,(Anchor(2,2,3),))

    def test_code_range_has_inclusive_product_bound(self):
        settings = CodeRange.decode([2,17])
        top = MAX_TIME//settings.last
        self.assertEqual(settings.maximum_tick,top)
        item = Anchor.decode([top,0,MAX_TIME],settings)
        self.assertEqual(item.tick,top)
        with self.assertRaisesRegex(ClockError,'anchor tick'):
            Anchor.decode([top+1,0,MAX_TIME],settings)

    def test_invalid_ranges_are_rejected_before_fitting(self):
        cases = ([0,10],[12,10],[True,10],[1,65537],[1],[],[1,2,3],None)
        for invalid in cases:
            with self.subTest(data=invalid):
                with self.assertRaises(ClockError):
                    CodeRange.decode(invalid)

    def test_duplicate_epoch_is_rejected_even_with_different_value(self):
        with self.assertRaisesRegex(ClockError,'duplicate anchor tick'):
            request(anchors=[[1,15,19],[1,19,22]])

    def test_tick_time_and_probe_require_actual_integers(self):
        for point in ([0,0,17],[1,-1,17],[1,20,17],[1,1.0,17],[1,1,False],[1,1],[1,1,17,18]):
            with self.subTest(point=point):
                with self.assertRaises(ClockError):
                    request(anchors=[point])
        for probe in (True,0,MAX_TIME):
            with self.subTest(probe=probe):
                with self.assertRaisesRegex(ClockError,'probe'):
                    request(probe=probe)

    def test_catalog_reuse_checks_the_current_scale_limit(self):
        catalog = AnchorCatalog.decode([[MAX_TIME//4,0,MAX_TIME]])
        self.assertIs(catalog.settings([1,4],123).anchors,catalog.anchors)
        with self.assertRaisesRegex(ClockError,'catalog'):
            catalog.settings([1,5],123)
        with self.assertRaisesRegex(ClockError,'probe'):
            catalog.settings([1,4],MAX_TIME)

    def test_rejected_install_keeps_previous_fit_sources(self):
        shelf = CatalogShelf(limit=2,pool=2)
        west = AnchorCatalog.decode([[1,1,1]])
        east = AnchorCatalog.decode([[2,2,2],[3,3,3]])
        shelf.install('west',west)
        with self.assertRaisesRegex(ClockError,'already exists'):
            shelf.install('west',east)
        with self.assertRaisesRegex(ClockError,'capacity'):
            shelf.install('east',east)
        self.assertIs(shelf.find('west'),west)
        shelf.remove('west')
        shelf.install('east',east)
        self.assertIs(shelf.find('east'),east)
