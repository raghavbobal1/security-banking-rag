import unittest
from datetime import date

from handbook import EDITIONS
from retrieval import NoEdition, rank, search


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


class ScopeTests(unittest.TestCase):
    def lookup(self, query, limit=3):
        return search(query, date(2026, 12, 1), limit)

    def test_uncovered_topics_have_no_citation_even_with_keyword_hits(self):
        for query in ["What is the USD cutoff?", "US$10,000 second reviewer",
                      "C$10,000 vs USD threshold", "ＵＳＤ cutoff", "€ amount limit",
                      "wire cutoff time", "mortgage limit", "W99 threshold",
                      "What is the daily wire limit?", "W01 GBP cutoff"]:
            with self.subTest(query=query):
                result = self.lookup(query)
                self.assertEqual(result.status, "unsupported")
                self.assertEqual(result.matches, ())

    def test_dated_results_and_limit(self):
        result = self.lookup("Does C$10,000 require a second reviewer?", 1)
        self.assertEqual(result.status, "matched")
        self.assertEqual(result.version, 2)
        self.assertEqual(result.as_of, result.effective)
        self.assertEqual(result.matches[0].clause.code, "W01")
        self.assertEqual(len(self.lookup("creator and changed instructions", 1).matches), 1)

    def test_no_signal_and_bad_inputs(self):
        self.assertEqual(self.lookup("wire policy").status, "no_match")
        for query, limit in [("  ", 1), ("a" * 181, 1), ("second", 0), ("second", 4)]:
            with self.assertRaises(ValueError):
                self.lookup(query, limit)
        with self.assertRaises(NoEdition):
            search("cutoff", date(2025, 11, 30))
        self.assertEqual(search("C$10k cutoff", date(2026, 11, 30)).version, 1)

    def test_unknown_currency_words_cannot_disappear_during_tokenization(self):
        for q in ["美元 cutoff", "руб limit", "ＵＳＤ second reviewer", "यूएसडी threshold"]:
            with self.subTest(q=q):
                result = self.lookup(q)
                self.assertEqual(result.status, "unsupported")
                self.assertEqual(result.matches, ())
        self.assertEqual(self.lookup("“C$10,000” — second reviewer?").status, "matched")
