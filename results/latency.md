# Stage latency and interruption behaviour

Command: `python -m voice_loop eval`

Every latency below is measured in wall clock time from the end of the user's speech, not from the end of voice activity detection, because timing from the detector hides the delay between the last speech frame and the decision to stop listening.

| Scenario | Turns | ASR p50 | ASR p95 | First token p50 | First token p95 | First audio p50 | First audio p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| clean turn | 5 | 254.9 ms | 257.1 ms | 257.0 ms | 259.2 ms | 260.1 ms | 262.3 ms |
| barge in | 3 | 255.9 ms | 255.9 ms | 278.0 ms | 278.1 ms | 321.3 ms | 321.4 ms |
| barge inside the hangover | 3 | 115.2 ms | 115.5 ms | 137.3 ms | 137.6 ms | 180.6 ms | 180.9 ms |
| noise only | 5 | 256.8 ms | 258.0 ms | 278.9 ms | 280.1 ms | 322.2 ms | 323.5 ms |
| second speaker | 5 | 257.2 ms | 258.5 ms | 279.3 ms | 280.6 ms | 322.6 ms | 324.0 ms |

| Scenario | Barge ins | Rejected as another voice | Cancellations | Median decision delay | False interruptions |
| --- | ---: | ---: | ---: | ---: | ---: |
| clean turn | 0 | 0 | 0 | n/a | 0 |
| barge in | 3 | 0 | 3 | 764.7 ms | 0 |
| barge inside the hangover | 3 | 0 | 3 | 306.6 ms | 0 |
| noise only | 0 | 0 | 0 | n/a | 0 |
| second speaker | 0 | 5 | 0 | n/a | 0 |

A barge in counts as false when it happens in a scenario where the user did not speak, which here means the noise and second speaker rows. Both run five attempts, so the false interruption rate is that count over five.

One reading note on the first table. In the four scenarios with a live microphone the model and speech stages share the loop with incoming audio, so their timings include that sharing and read higher than the clean turn row, which is the uncontended number. That is a property of this single threaded harness, not of the stages.

## Background noise the fixed gate cannot survive

The same scenario at rising noise levels, with a fixed gate against one that calibrates a noise floor from its first frames. Both now interrupt at every level above the quietest, because the microphone runs its own detector and that detector calibrates on the silence before the noise starts, so it has nothing to calibrate against. An earlier version of this table showed the adaptive gate holding, and that was measured when the microphone shared the user's detector, which had already heard speech. The correction is the point: the floor only helps if the noise is present while it calibrates:

| Noise amplitude | Fixed gate interruptions | Adaptive gate interruptions |
| --- | ---: | ---: |
| 0.012 | 0 | 0 |
| 0.030 | 1 | 1 |
| 0.050 | 1 | 1 |
| 0.080 | 1 | 1 |

## What the hangover costs and what it buys

The hangover is how long the detector waits after the last speech frame before it declares the turn over. It is most of the latency above, and it is the thing that stops the assistant interrupting the user at a breath. The last column is whether the detector ended the turn at a 150 ms pause in the middle of the utterance and then heard speech again, which is a cut off:

| Hangover frames | Hangover ms | First audio ms | Cut off at the pause |
| ---: | ---: | ---: | ---: |
| 4 | 80 | 99.4 | 1 |
| 6 | 120 | 139.5 | 1 |
| 8 | 160 | 179.4 | 1 |
| 9 | 180 | 200.6 | 1 |
| 10 | 200 | 220.4 | 0 |
| 11 | 220 | 241.4 | 0 |
| 12 | 240 | 259.8 | 0 |
| 16 | 320 | 340.4 | 0 |

What these numbers are not. The speech recogniser, the language model and the speech synthesiser are scripted stand ins that return fixed text and synthetic frames, so their timings show the shape of the pipeline rather than the speed of a real stack. The voice activity detector and the barge in decision are real and run on real audio, so the interruption behaviour and the detection delay are measurements rather than simulations.
