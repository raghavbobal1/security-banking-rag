import unittest

from handbook import EDITIONS
from retrieval import rank


class RankingTests(unittest.TestCase):
    def test_original_clause_and_stable_link_in_each_edition(self):
        for edition in EDITIONS:
            match, = rank(edition, "Does C$10,000 require a second reviewer?")
            self.assertEqual(match.clause, edition.clauses[0])
            self.assertEqual(match.source, f"/api/policies/{edition.version}/W01")
            self.assertEqual(match.matched_terms, ("reviewer", "second"))

    def test_more_specific_match_first_and_repetition_has_no_weight(self):
        query = "Changed beneficiary instructions and second reviewer"
        result = rank(EDITIONS[-1], query)
        self.assertEqual([m.clause.code for m in result], ["W02", "W01"])
        self.assertGreater(result[0].score, result[1].score)
        self.assertEqual(rank(EDITIONS[-1], query + " SECOND second"), result)

    def test_explicit_code_and_aliases(self):
        for query, code in [("w03 and changed instructions", "W03"),
                            ("Can I review my own wire?", "W03"),
                            ("verify recipient", "W02"), ("dual review", "W01")]:
            self.assertEqual(rank(EDITIONS[-1], query)[0].clause.code, code)

    def test_stable_ties_and_weak_overlap(self):
        edition = EDITIONS[1]
        flipped = edition.model_copy(update={"clauses": edition.clauses[::-1]})
        self.assertEqual(rank(edition, "creator second"), rank(flipped, "second creator"))
        for query in ["wire review", "reviewer", "???", "CAD 10,000", "mortgage rates"]:
            self.assertEqual(rank(edition, query), ())
