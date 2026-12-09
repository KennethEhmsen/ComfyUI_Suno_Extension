"""Send to Ableton: WAV writing, tempo detection and the Live Set we build from a template."""

import gzip
import re
import wave
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from suno_ext import ableton as A

# A tiny stand-in for Live's DefaultLiveSet.als (the real one is Ableton's and is read from the user's install).
TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<Ableton MajorVersion="5" MinorVersion="12.0_12117" SchemaChangeCount="10" Creator="Ableton Live 12.1">
<LiveSet>
<NextPointeeId Value="500" />
<Tracks>
<MidiTrack Id="12"><Name><EffectiveName Value="1-MIDI" /><UserName Value="" /></Name>
<DeviceChain><Mixer><Volume><AutomationTarget Id="100" /></Volume></Mixer></DeviceChain></MidiTrack>
<AudioTrack Id="8"><Name><EffectiveName Value="3-Audio" /><UserName Value="" /></Name><Color Value="20" />
<TrackGroupId Value="-1" />
<DeviceChain>
<Mixer><Speaker><Manual Value="true" /><AutomationTarget Id="101" /></Speaker>
<Volume><Manual Value="1" /><AutomationTarget Id="102" /><ModulationTarget Id="103" /></Volume></Mixer>
<MainSequencer><ClipSlotList><ClipSlot Id="0" /></ClipSlotList>
<Sample><ArrangerAutomation><Events /></ArrangerAutomation></Sample>
<VolumeModulationTarget Id="104" /><Pointee Id="105" /></MainSequencer>
</DeviceChain></AudioTrack>
<ReturnTrack Id="2"><Name><EffectiveName Value="A-Reverb" /></Name>
<DeviceChain><Mixer><Volume><AutomationTarget Id="106" /></Volume></Mixer></DeviceChain></ReturnTrack>
</Tracks>
<MainTrack><AutomationEnvelopes><Envelopes>
<AutomationEnvelope Id="0"><EnvelopeTarget><PointeeId Value="10" /></EnvelopeTarget>
<Automation><Events><EnumEvent Id="0" Time="-63072000" Value="201" /></Events></Automation></AutomationEnvelope>
<AutomationEnvelope Id="1"><EnvelopeTarget><PointeeId Value="8" /></EnvelopeTarget>
<Automation><Events><FloatEvent Id="0" Time="-63072000" Value="120" /></Events></Automation></AutomationEnvelope>
</Envelopes></AutomationEnvelopes>
<DeviceChain><Mixer><Tempo><Manual Value="120" /><AutomationTarget Id="8" /></Tempo>
<TimeSignature><Manual Value="201" /><AutomationTarget Id="10" /></TimeSignature></Mixer></DeviceChain>
</MainTrack>
<Annotation Value="" />
<SelectedDocumentViewInMainWindow Value="1" />
</LiveSet>
</Ableton>
"""


def clicks(bpm, seconds=40, sr=44100):
    rng = np.random.default_rng(1)
    x = rng.standard_normal(int(seconds * sr)) * 0.01
    hit = np.exp(-np.arange(800) / 120) * np.sin(np.arange(800) * 0.3)
    t, i = 0.0, 0
    while t < seconds - 1:
        n = int(t * sr)
        x[n:n + 800] += (1.0 if i % 4 == 0 else 0.6) * hit
        t, i = t + 60.0 / bpm, i + 1
    return x.astype(np.float32)


@pytest.mark.parametrize("bpm", [93, 120, 128, 140, 174])
def test_detect_bpm(bpm):
    assert A.detect_bpm(clicks(bpm), 44100) == pytest.approx(bpm, abs=0.5)


def test_detect_bpm_silence():
    assert A.detect_bpm(np.zeros(44100 * 10, dtype=np.float32), 44100) == 0.0


@pytest.mark.parametrize("bits", [16, 24])
def test_write_wav(tmp_path, bits):
    data = np.stack([np.linspace(-1, 1, 1000), np.zeros(1000)]).astype(np.float32)
    p = tmp_path / "x.wav"
    A.write_wav(p, data, 48000, bits)
    with wave.open(str(p)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (2, bits // 8, 48000, 1000)
        frames = w.readframes(2)
    if bits == 24:  # first left sample is -1.0 -> -8388607 as 24-bit little endian
        assert int.from_bytes(frames[:3], "little", signed=True) == -8388607


def _track(name, **kw):
    t = {"name": name, "color": 4, "muted": False, "warp_mode": 4, "abs_path": f"C:/x/{name}.wav",
         "rel_path": f"Samples/Imported/{name}.wav", "seconds": 30.0, "frames": 1323000, "sample_rate": 44100,
         "size": 100, "mtime": 1}
    t.update(kw)
    return t


def test_build_live_set():
    tracks = [_track("Vocals"), _track("Drums", warp_mode=None), _track("Original mix", muted=True)]
    out = A.build_live_set(TEMPLATE.encode(), tracks, 128.0, "3/4", "hello")
    xml = gzip.decompress(out).decode()
    assert xml.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    root = ET.fromstring(xml)
    ls = root.find("LiveSet")
    kinds = [(t.tag, t.find("Name/EffectiveName").get("Value")) for t in ls.find("Tracks")]
    assert kinds == [("AudioTrack", "Vocals"), ("AudioTrack", "Drums"), ("AudioTrack", "Original mix"),
                     ("ReturnTrack", "A-Reverb")]
    # every automation target / pointee id is unique and below NextPointeeId
    ids = [int(v) for _, v in re.findall(r'<(\w*Target|Pointee) Id="(\d+)"', xml)]
    assert len(ids) == len(set(ids))
    assert max(ids) < int(ls.find("NextPointeeId").get("Value"))
    track_ids = [t.get("Id") for t in ls.find("Tracks")]
    assert len(track_ids) == len(set(track_ids))
    # tempo and time signature (3/4 -> 2 + 99*2) on the main track and its automation
    assert ls.find("MainTrack/DeviceChain/Mixer/Tempo/Manual").get("Value") == "128"
    assert 'FloatEvent Id="0" Time="-63072000" Value="128"' in xml
    assert ls.find("MainTrack/DeviceChain/Mixer/TimeSignature/Manual").get("Value") == "200"
    assert ls.find("Annotation").get("Value") == "hello"
    assert ls.find("SelectedDocumentViewInMainWindow").get("Value") == "0"
    v, d, m = ls.find("Tracks")[:3]
    clip = v.find(".//ArrangerAutomation/Events/AudioClip")
    assert clip.get("Time") == "0"
    beats = 30.0 * 128 / 60
    assert float(clip.find("CurrentEnd").get("Value")) == pytest.approx(beats)
    assert float(clip.find("Loop/LoopEnd").get("Value")) == pytest.approx(beats)
    assert clip.find("IsWarped").get("Value") == "true"
    assert clip.find("SampleRef/FileRef/RelativePath").get("Value") == "Samples/Imported/Vocals.wav"
    assert clip.find("SampleRef/FileRef/RelativePathType").get("Value") == "1"  # relative to the .als
    assert clip.find("IsInKey") is not None  # Live 12 clip fields
    unwarped = d.find(".//AudioClip")
    assert unwarped.find("IsWarped").get("Value") == "false"
    assert float(unwarped.find("Loop/LoopEnd").get("Value")) == pytest.approx(30.0)  # seconds when unwarped
    assert m.find("DeviceChain/Mixer/Speaker/Manual").get("Value") == "false"
    assert v.find("DeviceChain/Mixer/Speaker/Manual").get("Value") == "true"


def test_build_live_set_live11_and_errors():
    t11 = TEMPLATE.replace('MinorVersion="12.0_12117"', 'MinorVersion="11.0_433"').replace("MainTrack", "MasterTrack")
    xml = gzip.decompress(A.build_live_set(t11.encode(), [_track("Bass")], 100.0)).decode()
    assert "<IsInKey" not in xml and 'Tempo><Manual Value="100"' in xml
    with pytest.raises(ValueError):
        A.build_live_set(TEMPLATE.replace("11.0_433", "x").replace('MinorVersion="12.0_12117"',
                                                                  'MinorVersion="10.1_377"').encode(), [], 120.0)
    with pytest.raises(ValueError):
        A.build_live_set(b"<NotLive />", [], 120.0)


def test_find_live_template(tmp_path):
    p = tmp_path / "Mine.als"
    p.write_bytes(b"x")
    assert A.find_live_template(str(p)) == p
    assert A.find_live_template(str(tmp_path / "missing.als")) is None


def _run(tmp_path, monkeypatch, template=True, **kw):
    monkeypatch.setattr(A, "_output_root", lambda: tmp_path / "out")
    tpl = tmp_path / "DefaultLiveSet.als"
    tpl.write_bytes(gzip.compress(TEMPLATE.encode()))
    monkeypatch.setattr(A, "find_live_template", lambda explicit="": tpl if template else None)
    x = clicks(120, seconds=20)
    st = np.stack([x, x])[None]
    stems = {"stems": {"other": st * 0.1, "vocals": st * 0.2, "drums": st}, "sample_rate": 44100}
    args = dict(project_name="My Song", bpm=0.0, time_signature="4/4", warp=A.WARP_CHOICES[0], bit_depth="16-bit",
                open_in_ableton=False, stems=stems)
    args.update(kw)
    return A.SongForgeSendToAbleton().run(**args)


def test_node_end_to_end(tmp_path, monkeypatch):
    res = _run(tmp_path, monkeypatch, title="Neon / Drive", key="A minor (confidence 0.8)",
               audio_1={"waveform": np.zeros((1, 2, 4410), np.float32), "sample_rate": 44100},
               audio_names="Pad")
    als, folder, bpm = res["result"]
    assert bpm == 120.0
    assert als.endswith("Neon Drive.als") and folder.endswith("Neon Drive Project")
    wavs = sorted(p.name for p in (tmp_path / "out" / "Neon Drive Project" / "Samples" / "Imported").iterdir())
    assert wavs == [f"Neon Drive - {n} - 120 BPM - A minor.wav" for n in ("Drums", "Other", "Pad", "Vocals")]
    xml = gzip.decompress(open(als, "rb").read()).decode()
    names = re.findall(r'<AudioTrack Id="\d+".*?<EffectiveName Value="([^"]+)"', xml, flags=re.S)
    assert names == ["Vocals", "Drums", "Other", "Pad"]  # stems in a musical order, extra audio after
    assert "(detected)" in res["ui"]["text"][0]
    # a second run never overwrites the first project
    assert _run(tmp_path, monkeypatch, title="Neon / Drive", bpm=99.5)["result"][1].endswith("Neon Drive Project 2")


def test_node_without_ableton_still_writes_wavs(tmp_path, monkeypatch):
    res = _run(tmp_path, monkeypatch, template=False, bpm=90.0)
    assert res["result"][0] == ""
    assert "No Ableton Live template found" in res["ui"]["text"][0]
    assert len(list((tmp_path / "out" / "My Song Project" / "Samples" / "Imported").iterdir())) == 3


def test_node_needs_audio(tmp_path, monkeypatch):
    with pytest.raises(ValueError):
        _run(tmp_path, monkeypatch, stems=None)


def test_roformer_check(tmp_path, monkeypatch):
    import sys
    import types

    fp = types.SimpleNamespace(get_folder_paths=lambda kind: [str(tmp_path)])
    monkeypatch.setitem(sys.modules, "folder_paths", fp)
    (tmp_path / "ComfyUI-MelBandRoFormer").mkdir()  # a different pack: doesn't count
    assert A.roformer_installed() is False
    (tmp_path / "comfyui-roformer").mkdir()
    assert A.roformer_installed() is True


def test_output_folder_and_space_check(tmp_path, monkeypatch):
    res = _run(tmp_path, monkeypatch, bpm=120.0, output_folder=str(tmp_path / "elsewhere"))
    assert res["result"][1] == str(tmp_path / "elsewhere" / "My Song Project")

    import collections
    usage = collections.namedtuple("usage", "total used free")
    monkeypatch.setattr(A.shutil, "disk_usage", lambda p: usage(10**9, 10**9, 1000))
    with pytest.raises(OSError, match="Not enough space"):
        _run(tmp_path, monkeypatch, bpm=120.0, output_folder=str(tmp_path / "full"))
    assert not (tmp_path / "full" / "My Song Project").exists()


def test_failed_write_leaves_no_half_project(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(A, "write_wav", boom)
    with pytest.raises(OSError):
        _run(tmp_path, monkeypatch, bpm=120.0)
    assert not (tmp_path / "out" / "My Song Project").exists()
