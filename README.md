# voice-loop

A cascaded voice loop: voice activity detection, speech recognition, a language model and speech synthesis, with an explicit barge in decision and a cancellation that reaches both the model stream and the speech stream.

## Run

```bash
git clone https://github.com/arihntk/voice-loop
cd voice-loop
uv sync
uv run python -m voice_loop demo
uv run python -m voice_loop barge
uv run python -m voice_loop eval
```

The demo runs one clean turn and prints the stage timings. `barge` runs a turn where the user speaks again while the assistant is answering, and prints the cancellation records. `eval` runs every scenario and writes `results/latency.md`.

## Results

`results/latency.md` holds the stage timings and the interruption behaviour, with the command that produced it at the top.

On a clean turn the recogniser finishes about 250 ms after the end of the user's speech, the first model token arrives about 252 ms after it, and the first audio frame is emitted about 255 ms after it. A barge in is detected and acted on about 765 ms after the user's last speech frame when the user waits for the assistant to start, and about 307 ms when the user comes back in during the hangover, which the pipeline now catches because the microphone is monitored for the whole turn instead of only once the assistant has begun. Both the model stream and the speech stream are cancelled either way.

Those figures are larger than an earlier version of this file reported, and the earlier version was wrong in a way worth naming: it measured from the moment the detector declared the turn over rather than from the last frame of speech, which hid the endpointing delay entirely. Almost all of that 250 ms is the delay. Twelve hangover frames at 20 ms each, 240 ms, is the price of not cutting the user off at the first pause, and the number now says so instead of hiding it.

False interruptions were the limit of the first build: five attempts with a second speaker in the room produced five interruptions, because an energy threshold cannot tell one voice from another. The microphone now carries a pitch estimate alongside its energy, and a barge in is only acted on when the voice in it is within a third of an octave of the pitch the user was speaking at. The second speaker row now reads zero interruptions out of five, with every attempt rejected as another voice, and the user's own barge in is still caught at 764 ms. The scenario audio changed to match: the interrupting user now speaks at their own pitch rather than a different one, so the comparison against earlier runs is on different audio and the earlier five out of five was measured with the speaker and the user distinguished only by loudness. A confirmation window was tried as a fix, requiring a run of speech frames before cancelling, at one, five, eight and twelve frames. It changed the false interruption count not at all and only added delay, from 92 ms to 326 ms, because a second speaker is sustained speech rather than a transient. Separating two voices needs a speaker cue, not a longer gate.

The hangover is most of that 250 ms, so the results file also sweeps it. Measured in the same units, the first audio frame arrives about 94 ms after the last speech frame at a four frame hangover and about 174 ms at eight, and both of those settings end the turn inside a 150 ms pause in the middle of the user's sentence. Nine, ten and eleven frames were measured too; the cut offs stop at ten frames, 200 ms, and twelve frames is the default because it is the round setting above that line rather than the exact edge.

A detector that calibrates a noise floor from its first frames was tried against the fixed gate and no longer helps, because the microphone runs its own detector and calibrates on the silence before the noise starts. The results file keeps that sweep and says so rather than deleting the failed idea. It does not help with the second speaker, because a second voice is speech, not noise; the pitch estimate above is what deals with that.

Two things this cannot claim, and the numbers above should be read with both in mind. A cascaded pipeline like this one is pseudo full duplex: the user cannot be heard while the assistant speaks except as a signal to stop, so there is no overlap comprehension and no backchannels. And the recogniser, the model and the synthesiser are scripted stand ins that return fixed text and synthetic frames, so their timings show the shape of the pipeline rather than the speed of a real stack. The detector and the barge in decision are real and run on real audio, so the interruption behaviour and the decision delay are measurements, not simulations.

Every latency is measured from the end of the user's speech rather than from the end of the detector, because timing from the detector hides the delay between the last speech frame and the decision to stop listening.

## Files

`audio.py` builds and reads the signals the scenarios use. `vad.py` is the energy detector with start and hangover frames. `stages.py` holds the three stage protocols and the scripted implementations. `controller.py` is the turn state machine, the barge in record and the cancellation log. `pipeline.py` runs the loop and keeps the microphone streaming while the assistant speaks. `evaluate.py` runs the scenarios and writes the report. `cli.py` wires the commands.

## Paper

FireRedChat: A Pluggable, Full-Duplex Voice Interaction System with Cascaded and Semi-Cascaded Implementations. Chen et al. 2025.
https://arxiv.org/abs/2509.06502
