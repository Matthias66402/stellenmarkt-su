"""Tests für services/pii_masking.py - ohne DB und ohne Langfuse.

Aufruf im Projektverzeichnis: python -m unittest discover tests
"""
import json
import logging
import unittest

import services.pii_masking as pii


class _KnownNamesMixin:
    """Setzt eine feste Namensliste in den Cache (statt sie aus der DB zu laden)
    und stellt den vorherigen Zustand danach wieder her."""

    NAMES = [("Karin", "Müller"), ("Holger", "Kohl"), ("Tobias", "Brandt")]

    def setUp(self):
        self._saved = (pii._names_re, pii._names_loaded_at)
        pii._names_re = pii._build_names_re(self.NAMES)
        pii._names_loaded_at = float("inf")  # Cache gilt dauerhaft -> keine DB-Abfrage

    def tearDown(self):
        pii._names_re, pii._names_loaded_at = self._saved


class MaskTextTest(_KnownNamesMixin, unittest.TestCase):
    MASKED = {
        # Namen
        "Karin Müller, Bewerberin": "<NAME>, Bewerberin",
        "Müller, Karin": "<NAME>",
        "Frau Müller schreibt": "Frau <NAME> schreibt",
        "Holger  Kohl": "<NAME>",
        # Anschriften
        "Musterstraße 12, 12345 Berlin": "<ADRESSE>",
        "Max-Planck-Str. 3a<br>80331 München": "<ADRESSE>",
        "Berliner Straße 7": "<ADRESSE>",
        "Kaiserring 4": "<ADRESSE>",
        # Geburtsdatum (nur mit Kennzeichnung)
        "geb. 01.02.1985 in Köln": "geb. <GEBURTSDATUM> in Köln",
        "<strong>Geburtsdatum:</strong> 3. März 1990": "<strong>Geburtsdatum:</strong> <GEBURTSDATUM>",
        # Kontakt- und Bankdaten
        "IBAN: DE89 3704 0044 0532 0130 00": "IBAN: <IBAN>",
        "mail a.b@example.org": "mail <E-MAIL>",
        "Tel. +49 30 1234567": "Tel. <TELEFON>",
        "Tel. 0171/1234567. Danke": "Tel. <TELEFON>. Danke",  # Nummer am Satzende
        # Öffentliche IPs werden gekürzt
        "ip=84.17.42.11 device": "ip=84.17.42.0 device",
        "ip=2a02:8108:abcd:12::1": "ip=2a02:8108:abcd::/48",
    }

    KEPT = [
        "12345 Berlin",                       # Stellenort ohne Straße
        "2018–2021 bei Firma X",
        "seit 01.2020",
        "IP 01.02.2023",
        "Umsatz 0123456.78 EUR",
        "Python 3.12",
        "Version 1.2.3",
        "Monitoring 24/7",                    # endet auf "ring", ist aber keine Straße
        "Engineering 3 Jahre",
        "Platz 1 im Ranking",
        "um 12:34:56 Uhr",                    # Uhrzeit, keine IPv6
        "Hans-Böckler-GmbH",
        "Kohlenstoff",                        # Nachname nur als ganzes Wort
        "TB (Kurzname: ToBr)",                # short_name bleibt
        "Running on http://127.0.0.1:5003",   # interne IPs bleiben
        "172.18.0.5 - - GET /api/jobs",
    ]

    def test_masks_personal_data(self):
        for source, expected in self.MASKED.items():
            with self.subTest(source=source):
                self.assertEqual(pii.mask_text(source), expected)

    def test_keeps_non_personal_text(self):
        for source in self.KEPT:
            with self.subTest(source=source):
                self.assertEqual(pii.mask_text(source), source)

    def test_empty_input(self):
        self.assertEqual(pii.mask_text(""), "")
        self.assertIsNone(pii.mask_text(None))


class MaskValueTest(_KnownNamesMixin, unittest.TestCase):
    def test_json_with_escaped_umlauts(self):
        # So serialisiert Langfuse Input/Output (ensure_ascii=True): "Müller" -> "Müller".
        raw = json.dumps({"messages": [{"role": "user", "content": "Absender: Karin Müller, Musterstraße 12, 12345 Berlin"}],
                          "n": 3})
        self.assertIn("M\\u00fcller", raw)
        self.assertEqual(json.loads(pii.mask_value(raw)),
                         {"messages": [{"role": "user", "content": "Absender: <NAME>, <ADRESSE>"}], "n": 3})

    def test_unchanged_json_returned_as_is(self):
        raw = json.dumps({"a": 1, "text": "Python-Entwicklerin"})
        self.assertIs(pii.mask_value(raw), raw)

    def test_text_starting_like_json(self):
        self.assertEqual(pii.mask_value("[INFO] Karin Müller"), "[INFO] <NAME>")

    def test_sequences_and_other_types(self):
        self.assertEqual(pii.mask_value(("Karin Müller", "x")), ("<NAME>", "x"))
        self.assertEqual(pii.mask_value(["Tobias Brandt"]), ["<NAME>"])
        self.assertEqual(pii.mask_value(42), 42)


class KnownNamesTest(unittest.TestCase):
    def test_short_last_name_only_masked_with_first_name(self):
        names_re = pii._build_names_re([("Juri", "Ga")])
        self.assertEqual(names_re.sub("<NAME>", "Juri Ga und Ga"), "<NAME> und Ga")

    def test_no_names(self):
        self.assertIsNone(pii._build_names_re([]))


class LogMaskingTest(_KnownNamesMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self._factory = logging.getLogRecordFactory()
        self._installed = pii._log_masking_installed
        pii._log_masking_installed = False
        pii.install_log_masking()

    def tearDown(self):
        logging.setLogRecordFactory(self._factory)
        pii._log_masking_installed = self._installed
        super().tearDown()

    def test_log_lines_are_masked(self):
        with self.assertLogs("pii-test", level="WARNING") as logs:
            logging.getLogger("pii-test").warning("abgelehnt (ip=%s, user=%s)", "84.1.2.3", "Holger Kohl")
        self.assertEqual(logs.records[0].getMessage(), "abgelehnt (ip=84.1.2.0, user=<NAME>)")

    def test_broken_format_args_do_not_raise_in_factory(self):
        # Passen die Argumente nicht, lässt die Factory den Record unverändert -
        # den Formatfehler meldet logging dann wie ohne Maskierung beim Ausgeben.
        record = logging.getLogRecordFactory()("pii-test", logging.WARNING, __file__, 1,
                                               "zu wenige Argumente %s %s", ("a",), None)
        self.assertEqual(record.args, ("a",))


if __name__ == "__main__":
    unittest.main()
