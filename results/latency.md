# Stage latency and interruption behaviour

Command: `python -m voice_loop eval`

Every latency below is measured in wall clock time from the end of the user's speech, not from the end of voice activity detection, because timing from the detector hides the delay between the last speech frame and the decision to stop listening.

| Scenario | Turns | ASR p50 | ASR p95 | First token p50 | First token p95 | First audio p50 | First audio p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| clean turn | 5 | 254.6 ms | 255.8 ms | 256.7 ms | 257.8 ms | 259.8 ms | 260.9 ms |
| barge in | 3 | 259.4 ms | 259.6 ms | 281.5 ms | 281.8 ms | 324.8 ms | 325.2 ms |
| barge inside the hangover | 3 | 116.7 ms | 118.9 ms | 138.9 ms | 141.1 ms | 182.2 ms | 184.5 ms |
| noise only | 5 | 257.6 ms | 259.9 ms | 279.7 ms | 282.0 ms | 323.0 ms | 325.3 ms |
| second speaker | 5 | 256.8 ms | 257.0 ms | 279.0 ms | 279.2 ms | 322.4 ms | 322.6 ms |

| Scenario | Barge ins | Rejected as another voice | Cancellations | Median decision delay | False interruptions |
| --- | ---: | ---: | ---: | ---: | ---: |
| clean turn | 0 | 0 | 0 | n/a | 0 |
| barge in | 3 | 0 | 3 | 767.5 ms | 0 |
| barge inside the hangover | 3 | 0 | 3 | 308.3 ms | 0 |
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
| 4 | 80 | 99.0 | 1 |
| 6 | 120 | 139.9 | 1 |
| 8 | 160 | 179.7 | 1 |
| 9 | 180 | 199.3 | 1 |
| 10 | 200 | 219.5 | 0 |
| 11 | 220 | 239.9 | 0 |
| 12 | 240 | 263.5 | 0 |
| 16 | 320 | 345.8 | 0 |

## How far the pitch gate lets the user drift

The gate compares the interrupting voice against the pitch the user was speaking at. A user who comes back in at a different pitch, because they raised their voice or the estimate moved, should still be heard, so the sweep below walks the interrupting pitch away from the user's own, in both directions, and shows where the gate closes. The user speaks at 180 Hz in this scenario, and the threshold is 0.3 octaves:

| Interrupting pitch | Octaves from the user | Accepted | Rejected |
| ---: | ---: | ---: | ---: |
| 95 Hz | 0.92 | 0 | 1 |
| 130 Hz | 0.47 | 0 | 1 |
| 160 Hz | 0.17 | 1 | 0 |
| 180 Hz | 0.00 | 1 | 0 |
| 200 Hz | 0.15 | 1 | 0 |
| 220 Hz | 0.29 | 1 | 0 |
| 240 Hz | 0.42 | 0 | 1 |
| 260 Hz | 0.53 | 0 | 1 |

What these numbers are not. The speech recogniser, the language model and the speech synthesiser are scripted stand ins that return fixed text and synthetic frames, so their timings show the shape of the pipeline rather than the speed of a real stack. The voice activity detector and the barge in decision are real and run on real audio, so the interruption behaviour and the detection delay are measurements rather than simulations.
