# Stems to Ableton Live

**Send to Ableton** (Add Node → SongForge → Send to Ableton) turns stems into a ready Ableton Live Set:

- every stem is saved as a WAV in an Ableton project folder: `ComfyUI/output/ableton/<song> Project/Samples/Imported/`, named `<song> - Drums - 124 BPM - A minor.wav`, so you can also drag them in by hand;
- a Live Set `<song>.als` is written next to them with **one audio track per stem**, all starting at bar 1, in the arrangement, with the song's **tempo** and time signature set;
- the full song (`mix` input) becomes a muted **Original mix** track for A/B listening;
- with `open_in_ableton` on, Live opens the set straight away.

It spends no credits. Connect the stems of the free local splitter from the
[ComfyUI-Roformer](https://registry.comfy.org/nodes/comfyui-roformer) pack (Roformer Separate → `stems`), so no Suno or Mozart stem credits are used. Single stems from Suno Stems / Pick Stem, Mozart stems or any other node go into `audio_1` … `audio_4` (name them in `audio_names`).

**Install ComfyUI-Roformer first** (Manager → Custom Nodes Manager → search *ComfyUI-Roformer*, then restart ComfyUI). Opening the example without it makes ComfyUI list it under *Missing Node Packs* so you can install it from there, and adding Send to Ableton without it shows a reminder.

Example: `suno-11-stems-to-ableton.json` (Suno song → Load Audio → Roformer 6-stem split → Send to Ableton, with BPM and key from the free Suno Analyze).

## Tempo

`bpm` 0 means *detect it*: the node finds the tempo from the drums stem (or the whole song). You can also connect **Suno Analyze**'s `bpm` output; when Analyze has no answer it sends 0 and detection takes over. The tempo used is on the `bpm` output and in the node's text.

## Which Live

The Live Set is built from the `DefaultLiveSet.als` that comes with your own Ableton Live (Live 11 or 12, newest install found under `C:\ProgramData\Ableton` on Windows or `/Applications` on macOS), so it matches your Live version. Set `ableton_template` to use another `.als` as the starting point. Without Ableton installed the WAVs are still written.

`warp` *complex* or *beats* lets the clips follow tempo changes you make later in Live; *off* plays the files exactly as recorded.

Tested with Ableton Live 12 Suite on Windows.
