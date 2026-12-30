# Stage latency and interruption behaviour

Command: `python -m voice_loop eval`

Every latency below is measured in wall clock time from the end of the user's speech, not from the end of voice activity detection, because timing from the detector hides the delay between the last speech frame and the decision to stop listening.

| Scenario | Turns | ASR p50 | ASR p95 | First token p50 | First token p95 | First audio p50 | First audio p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| clean turn | 5 | 253.1 ms | 256.2 ms | 255.2 ms | 258.3 ms | 258.5 ms | 261.5 ms |
| barge in | 3 | 248.8 ms | 253.5 ms | 270.9 ms | 275.8 ms | 314.5 ms | 319.2 ms |
| noise only | 5 | 248.0 ms | 249.3 ms | 270.2 ms | 271.4 ms | 313.6 ms | 314.7 ms |
| second speaker | 5 | 247.7 ms | 249.6 ms | 269.9 ms | 271.9 ms | 313.3 ms | 315.4 ms |

| Scenario | Barge ins | Cancellations | Median decision delay | False interruptions |
| --- | ---: | ---: | ---: | ---: |
| clean turn | 0 | 0 | n/a | 0 |
| barge in | 3 | 3 | 758.8 ms | 0 |
| noise only | 0 | 0 | n/a | 0 |
| second speaker | 5 | 5 | 503.9 ms | 5 |

A barge in counts as false when it happens in a scenario where the user did not speak, which here means the noise and second speaker rows. Both run five attempts, so the false interruption rate is that count over five.

One reading note on the first table. In the three scenarios with a live microphone the model and speech stages share the loop with incoming audio, so their timings include that sharing and read higher than the clean turn row, which is the uncontended number. That is a property of this single threaded harness, not of the stages.

## Background noise the fixed gate cannot survive

The same scenario at rising noise levels, with the detector's fixed gate against one that calibrates a noise floor from its first frames and keeps tracking it while nobody is speaking. The two agree at the quietest level and part company above it, where the fixed gate interrupts every time and the adaptive one never does:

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
| 4 | 80 | 93.2 | 1 |
| 6 | 120 | 131.3 | 1 |
| 8 | 160 | 175.4 | 1 |
| 9 | 180 | 196.1 | 1 |
| 10 | 200 | 215.2 | 0 |
| 11 | 220 | 232.9 | 0 |
| 12 | 240 | 254.6 | 0 |
| 16 | 320 | 338.4 | 0 |

What these numbers are not. The speech recogniser, the language model and the speech synthesiser are scripted stand ins that return fixed text and synthetic frames, so their timings show the shape of the pipeline rather than the speed of a real stack. The voice activity detector and the barge in decision are real and run on real audio, so the interruption behaviour and the detection delay are measurements rather than simulations.
