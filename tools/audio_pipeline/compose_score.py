#!/usr/bin/env python3
"""Compose sweeping orchestral arrangements of Manic Miner's classical sources via FluidSynth.

Sources (Public Domain):
  - Johann Strauss II: The Blue Danube, Op. 314 (Title Screen Waltz)
  - Edvard Grieg: In the Hall of the Mountain King, Op. 23 (5 Orchestral Variations)
"""
from __future__ import annotations

import pathlib
import subprocess
import sys
import mido
import numpy as np
from scipy.io import wavfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
SF2_PATH = ROOT / "tools" / "audio_pipeline" / ".soundfonts" / "orchestra.sf2"
MUSIC_DIR = ROOT / "assets" / "audio" / "music"
SFX_DIR = ROOT / "assets" / "audio" / "sfx"
TICKS_PER_BEAT = 480
SAMPLE_RATE = 44100


def render_midi_to_wav(mid: mido.MidiFile, out_wav: pathlib.Path) -> None:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_mid = out_wav.with_suffix(".mid")
    mid.save(tmp_mid)
    cmd = [
        "fluidsynth",
        "-ni",
        "-g", "0.85",
        "-r", str(SAMPLE_RATE),
        "-F", str(out_wav),
        str(SF2_PATH),
        str(tmp_mid),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tmp_mid.unlink(missing_ok=True)


def add_note(track: mido.MidiTrack, ch: int, note: int, vel: int, start_tick: int, dur_tick: int, events: list) -> None:
    events.append((start_tick, 1, mido.Message("note_on", channel=ch, note=note, velocity=vel, time=0)))
    events.append((start_tick + dur_tick, 0, mido.Message("note_off", channel=ch, note=note, velocity=0, time=0)))


def flush_events(track: mido.MidiTrack, events: list) -> None:
    events.sort(key=lambda e: (e[0], e[1]))
    cur = 0
    for tick, _, msg in events:
        msg.time = max(0, tick - cur)
        track.append(msg)
        cur = tick


def build_blue_danube() -> mido.MidiFile:
    """Arrange The Blue Danube (3/4 Viennese Waltz in D major) with Strings, Horn, Flute, Harp."""
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tempo_us = 440000  # ~136 BPM waltz pulse

    mel_trk = mido.MidiTrack()
    acc_trk = mido.MidiTrack()
    harp_trk = mido.MidiTrack()
    bass_trk = mido.MidiTrack()
    mid.tracks.extend([mel_trk, acc_trk, harp_trk, bass_trk])

    mel_trk.append(mido.MetaMessage("set_tempo", tempo=tempo_us, time=0))
    mel_trk.append(mido.Message("program_change", channel=0, program=48, time=0))  # String Ensemble
    acc_trk.append(mido.Message("program_change", channel=1, program=60, time=0))  # French Horn
    harp_trk.append(mido.Message("program_change", channel=2, program=46, time=0)) # Orchestral Harp
    bass_trk.append(mido.Message("program_change", channel=3, program=45, time=0)) # Pizzicato Strings

    mel_ev, acc_ev, harp_ev, bass_ev = [], [], [], []
    beat = TICKS_PER_BEAT
    bar = 3 * beat

    # Iconic D-major arpeggio motif + answering A7 motif + Waltz B section
    # (note, start_beat, dur_beats, vel)
    waltz_a = [
        (62, 0, 1, 78), (62, 1, 1, 82), (66, 2, 1, 86),
        (69, 3, 1, 92), (69, 4, 1, 84), (81, 5, 1, 90), (81, 6, 1, 76),
        (78, 7, 1, 84), (78, 8, 1, 74),
        (62, 9, 1, 78), (62, 10, 1, 82), (66, 11, 1, 86),
        (69, 12, 1, 92), (69, 13, 1, 84), (79, 14, 1, 90), (79, 15, 1, 76),
        (76, 16, 1, 84), (76, 17, 1, 74),
        (61, 18, 1, 78), (64, 19, 1, 82), (69, 20, 1, 88),
        (73, 21, 1, 92), (79, 22, 1, 88), (79, 23, 1, 76),
    ]
    waltz_b = [
        (74, 0, 2, 94), (76, 2, 1, 88),
        (78, 3, 2, 96), (74, 5, 1, 84),
        (71, 6, 2, 90), (74, 8, 1, 86),
        (69, 9, 3, 88),
        (67, 12, 2, 86), (69, 14, 1, 82),
        (71, 15, 2, 90), (67, 17, 1, 82),
        (64, 18, 2, 84), (66, 20, 1, 82),
        (62, 21, 3, 88),
    ]

    sections = [(waltz_a, 0), (waltz_b, 8 * bar)]
    for motif, base_tick in sections:
        for n, sb, db, v in motif:
            add_note(mel_trk, 0, n, v, base_tick + sb * beat, int(db * beat * 0.92), mel_ev)
            add_note(acc_trk, 1, n - 12, int(v * 0.72), base_tick + sb * beat, int(db * beat * 0.85), acc_ev)

    # 16 bars of classic 3/4 oom-pah-pah pizzicato + harp sweeps
    chords = [
        (50, [57, 62, 66]), (50, [57, 62, 66]), (50, [57, 62, 66]), (45, [57, 61, 64]),
        (45, [57, 61, 64]), (45, [57, 61, 64]), (45, [57, 61, 64]), (50, [57, 62, 66]),
        (50, [57, 62, 66]), (47, [59, 62, 67]), (43, [55, 59, 62]), (50, [57, 62, 66]),
        (43, [55, 59, 62]), (45, [57, 61, 64]), (45, [57, 61, 64]), (50, [57, 62, 66]),
    ]
    for b_idx, (root_n, triad) in enumerate(chords):
        t0 = b_idx * bar
        add_note(bass_trk, 3, root_n, 84, t0, int(beat * 0.7), bass_ev)
        for tn in triad:
            add_note(bass_trk, 3, tn, 62, t0 + beat, int(beat * 0.45), bass_ev)
            add_note(bass_trk, 3, tn, 58, t0 + 2 * beat, int(beat * 0.45), bass_ev)
        if b_idx % 2 == 0:
            for idx, hn in enumerate(triad):
                add_note(harp_trk, 2, hn + 12, 68, t0 + idx * (beat // 3), beat, harp_ev)

    flush_events(mel_trk, mel_ev)
    flush_events(acc_trk, acc_ev)
    flush_events(harp_trk, harp_ev)
    flush_events(bass_trk, bass_ev)
    return mid


def build_mountain_king(variation: int) -> mido.MidiFile:
    """Arrange In the Hall of the Mountain King (B minor) across 5 orchestral variations."""
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    # Variation 1..4 + 5 (Climax)
    bpm = {1: 112, 2: 120, 3: 128, 4: 138, 5: 156}[variation]
    tempo_us = int(60_000_000 / bpm)

    lead_trk = mido.MidiTrack()
    harm_trk = mido.MidiTrack()
    bass_trk = mido.MidiTrack()
    perc_trk = mido.MidiTrack()
    mid.tracks.extend([lead_trk, harm_trk, bass_trk, perc_trk])

    lead_trk.append(mido.MetaMessage("set_tempo", tempo=tempo_us, time=0))

    # Orchestration shifts per variation
    prog_map = {
        1: (70, 45, 42, 47), # Bassoon, Pizzicato, Cello, Timpani
        2: (12, 73, 45, 47), # Marimba/Xylophone, Flute, Pizzicato, Timpani
        3: (48, 60, 43, 47), # String Ensemble, French Horn, Contrabass, Timpani
        4: (56, 48, 58, 47), # Trumpet, Strings, Tuba, Timpani
        5: (61, 48, 58, 47), # Brass Section, Strings, Tuba, Timpani
    }
    p_lead, p_harm, p_bass, p_perc = prog_map[variation]
    lead_trk.append(mido.Message("program_change", channel=0, program=p_lead, time=0))
    harm_trk.append(mido.Message("program_change", channel=1, program=p_harm, time=0))
    bass_trk.append(mido.Message("program_change", channel=2, program=p_bass, time=0))
    perc_trk.append(mido.Message("program_change", channel=9, program=0, time=0))

    lead_ev, harm_ev, bass_ev, perc_ev = [], [], [], []
    eighth = TICKS_PER_BEAT // 2

    # Grieg's B-minor motif (2 bars = 16 eighth-notes, repeated and transposed to F# minor)
    # B3=47, C#4=49, D4=50, E4=52, F#4=54, G4=55, A#4=58, B4=59
    motif_b = [
        (47, 1), (49, 1), (50, 1), (52, 1), (54, 1), (50, 1), (54, 2),
        (53, 1), (49, 1), (53, 2), (52, 1), (48, 1), (52, 2),
        (47, 1), (49, 1), (50, 1), (52, 1), (54, 1), (50, 1), (54, 1), (59, 1),
        (57, 1), (54, 1), (50, 1), (54, 1), (57, 4),
    ]
    # Second phrase (F# major / D major lift)
    motif_lift = [
        (54, 1), (56, 1), (57, 1), (59, 1), (61, 1), (57, 1), (61, 2),
        (62, 1), (57, 1), (62, 2), (61, 1), (57, 1), (61, 2),
        (54, 1), (56, 1), (57, 1), (59, 1), (61, 1), (57, 1), (61, 1), (66, 1),
        (64, 1), (61, 1), (57, 1), (54, 1), (59, 4),
    ]

    octave_shift = 0 if variation == 1 else 12
    base_vel = 68 + variation * 10
    cur_tick = 0

    for phrase in (motif_b, motif_lift, motif_b):
        for note, dur_eighths in phrase:
            dur = dur_eighths * eighth
            n_play = note + octave_shift
            add_note(lead_trk, 0, n_play, min(120, base_vel), cur_tick, int(dur * 0.85), lead_ev)
            if variation >= 2:
                add_note(harm_trk, 1, n_play - 12 if variation >= 3 else n_play, min(110, base_vel - 12), cur_tick, int(dur * 0.9), harm_ev)
            # Pedal bass B2 / F#2 on quarter beats
            if (cur_tick % TICKS_PER_BEAT) == 0:
                b_note = 35 if phrase is motif_b else 42
                add_note(bass_trk, 2, b_note, min(115, base_vel), cur_tick, int(TICKS_PER_BEAT * 0.75), bass_ev)
                if variation >= 3:
                    add_note(perc_trk, 9, 36 if variation < 5 else 35, 85 + variation * 5, cur_tick, eighth, perc_ev)
            cur_tick += dur

    # Cymbal crash on climax final bar
    if variation >= 4:
        add_note(perc_trk, 9, 49, 105, cur_tick - 4 * eighth, TICKS_PER_BEAT * 2, perc_ev)

    flush_events(lead_trk, lead_ev)
    flush_events(harm_trk, harm_ev)
    flush_events(bass_trk, bass_ev)
    flush_events(perc_trk, perc_ev)
    return mid


def synthesize_sfx() -> None:
    SFX_DIR.mkdir(parents=True, exist_ok=True)

    def write_wav(name: str, data: np.ndarray) -> None:
        clipped = np.clip(data, -0.95, 0.95)
        pcm = (clipped * 32767.0).astype(np.int16)
        wavfile.write(SFX_DIR / name, SAMPLE_RATE, pcm)

    # 1. Jump (crisp upward chirp)
    t = np.linspace(0, 0.16, int(SAMPLE_RATE * 0.16), endpoint=False)
    freq = np.linspace(260, 680, len(t))
    env = np.exp(-t * 14.0)
    write_wav("jump.wav", 0.35 * np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * env)

    # 2. Item Collect (bright orchestral chime)
    t = np.linspace(0, 0.35, int(SAMPLE_RATE * 0.35), endpoint=False)
    sig = (0.3 * np.sin(2 * np.pi * 880 * t) + 0.25 * np.sin(2 * np.pi * 1318.5 * t)) * np.exp(-t * 9.0)
    write_wav("item_collect.wav", sig)

    # 3. Crumble (rock debris crunch)
    t = np.linspace(0, 0.14, int(SAMPLE_RATE * 0.14), endpoint=False)
    rng = np.random.default_rng(42)
    noise = rng.uniform(-1.0, 1.0, len(t))
    write_wav("crumble.wav", 0.25 * noise * np.exp(-t * 18.0))

    # 4. Portal Open (majestic chord swell)
    t = np.linspace(0, 0.7, int(SAMPLE_RATE * 0.7), endpoint=False)
    sig = sum(0.18 * np.sin(2 * np.pi * f * t) for f in (440, 554.37, 659.25, 880)) * np.exp(-t * 3.5)
    write_wav("portal_open.wav", sig)

    # 5. Cavern Clear (fanfare arpeggio)
    t = np.linspace(0, 0.85, int(SAMPLE_RATE * 0.85), endpoint=False)
    sig = np.zeros_like(t)
    for idx, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
        s = int(idx * 0.12 * SAMPLE_RATE)
        sub_t = np.maximum(0.0, t[s:] - idx * 0.12)
        sig[s:] += 0.22 * np.sin(2 * np.pi * f * sub_t) * np.exp(-sub_t * 5.0)
    write_wav("cavern_clear.wav", sig)

    # 6. Death (descending brass/thud)
    t = np.linspace(0, 0.45, int(SAMPLE_RATE * 0.45), endpoint=False)
    freq = np.linspace(340, 75, len(t))
    write_wav("death.wav", 0.45 * np.tanh(1.8 * np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE)) * np.exp(-t * 5.5))

    # 7. Extra Life
    t = np.linspace(0, 0.6, int(SAMPLE_RATE * 0.6), endpoint=False)
    sig = (0.28 * np.sin(2 * np.pi * 1046.5 * t) + 0.28 * np.sin(2 * np.pi * 1567.98 * t)) * np.exp(-t * 4.5)
    write_wav("extra_life.wav", sig)


def main() -> int:
    if not SF2_PATH.exists():
        print(f"ERROR: Missing SoundFont at {SF2_PATH}. Run ensure_soundfont.py first.", file=sys.stderr)
        return 1

    print("Rendering Blue Danube orchestral waltz...")
    render_midi_to_wav(build_blue_danube(), MUSIC_DIR / "blue_danube.wav")

    for var in range(1, 6):
        name = "mountain_king_climax.wav" if var == 5 else f"mountain_king_var{var}.wav"
        print(f"Rendering {name}...")
        render_midi_to_wav(build_mountain_king(var), MUSIC_DIR / name)

    print("Synthesizing SFX...")
    synthesize_sfx()
    print("Audio pipeline complete!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
