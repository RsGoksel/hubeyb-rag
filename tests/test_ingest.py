"""Faz 1 birim testleri — ağ gerektirmez.

Çalıştırma:  python -m pytest tests -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ingest"))

from common import slugify, video_dir  # noqa: E402
from subtitles import cues_to_plain_text, parse_cues, parse_timestamp  # noqa: E402


class TestSlugify:
    def test_turkce_karakterler_ascii_ye_cevrilir(self):
        assert slugify("İneğin Rengini Sormayın") == "inegin-rengini-sormayin"

    def test_soru_isareti_ve_tirnak_atilir(self):
        assert slugify('ALLAH BEDDUA EDER Mİ? "Kurandaki"') == "allah-beddua-eder-mi-kurandaki"

    def test_hashtag_ve_bosluklar(self):
        assert slugify("NEDEN İNANÇ DAHA ÖNEMLİ?  #kuran") == "neden-inanc-daha-onemli-kuran"

    def test_uzun_baslik_kelime_sinirinda_kesilir(self):
        out = slugify("a" * 20 + " " + "b" * 20 + " " + "c" * 40, max_len=45)
        assert len(out) <= 45
        assert not out.endswith("-")

    def test_bos_baslik(self):
        assert slugify("") == "isimsiz"
        assert slugify("???") == "isimsiz"


class TestVideoDir:
    def test_yil_ve_tarih_hiyerarsisi(self):
        d = video_dir("20230311", "vLU7cOG7fEA", "Araf 179")
        assert d.parent.name == "2023"
        assert d.name == "2023-03-11__vLU7cOG7fEA__araf-179"

    def test_tarihsiz_video_bilinmeyen_altina_duser(self):
        d = video_dir(None, "abc123", "Test")
        assert d.parent.name == "bilinmeyen"
        assert d.name.startswith("0000-00-00__abc123__")

    def test_bozuk_tarih_bilinmeyen_altina_duser(self):
        assert video_dir("2023", "abc123", "Test").parent.name == "bilinmeyen"


class TestParseTimestamp:
    def test_saatli_biçim(self):
        assert parse_timestamp("00:01:02.500") == 62.5

    def test_saatsiz_biçim(self):
        assert parse_timestamp("01:02.500") == 62.5

    def test_srt_virgul(self):
        assert parse_timestamp("00:00:05,250") == 5.25

    def test_saat_tasimasi(self):
        assert parse_timestamp("01:00:00.000") == 3600.0

    def test_gecersiz(self):
        assert parse_timestamp("merhaba") is None


VTT = """WEBVTT

00:00:00.000 --> 00:00:02.500
Selamun aleykum

00:00:02.500 --> 00:00:05.000
Bugün <c.colorE5E5E5>Nisa 34</c> ayetini
konuşacağız

00:00:05.000 --> 00:00:07.000
konuşacağız
"""

SRT = """1
00:00:00,000 --> 00:00:02,500
Birinci satır

2
00:00:02,500 --> 00:00:04,000
İkinci satır
"""


class TestParseCues:
    def test_vtt_ayristirilir(self):
        cues = parse_cues(VTT)
        assert cues[0] == {"start": 0.0, "end": 2.5, "text": "Selamun aleykum"}

    def test_html_etiketleri_temizlenir(self):
        assert "Nisa 34" in parse_cues(VTT)[1]["text"]
        assert "<c." not in parse_cues(VTT)[1]["text"]

    def test_cok_satirli_cue_birlestirilir(self):
        assert parse_cues(VTT)[1]["text"] == "Bugün Nisa 34 ayetini konuşacağız"

    def test_ardisik_tekrar_birlestirilir_ve_end_uzatilir(self):
        # YouTube kayan altyazılarında aynı metin ardışık cue'larda tekrarlanır
        cues = parse_cues(VTT)
        assert len(cues) == 2
        assert cues[1]["end"] == 7.0

    def test_srt_ayni_ayristiriciyla_calisir(self):
        cues = parse_cues(SRT)
        assert len(cues) == 2
        assert cues[0]["text"] == "Birinci satır"

    def test_bos_girdi(self):
        assert parse_cues("") == []
        assert parse_cues("WEBVTT\n\n") == []


class TestPlainText:
    def test_cue_lar_bosluklu_birlestirilir(self):
        assert cues_to_plain_text(parse_cues(SRT)) == "Birinci satır İkinci satır"

    def test_bos_liste(self):
        assert cues_to_plain_text([]) == ""
