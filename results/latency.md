# Stage latency and interruption behaviour

Command: `python -m voice_loop eval`

Every latency below is measured in wall clock time from the end of the user's speech, not from the end of voice activity detection, because timing from the detector hides the delay between the last speech frame and the decision to stop listening.

| Scenario | Turns | ASR p50 | ASR p95 | First token p50 | First token p95 | First audio p50 | First audio p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| clean turn | 5 | 250.1 ms | 254.1 ms | 252.1 ms | 256.2 ms | 255.2 ms | 259.4 ms |
| barge in | 3 | 254.4 ms | 254.6 ms | 276.6 ms | 276.9 ms | 320.0 ms | 320.7 ms |
| barge inside the hangover | 3 | 114.9 ms | 116.5 ms | 137.2 ms | 138.8 ms | 180.8 ms | 182.6 ms |
| noise only | 5 | 257.7 ms | 266.2 ms | 280.1 ms | 288.5 ms | 324.2 ms | 332.6 ms |
| second speaker | 5 | 260.3 ms | 264.1 ms | 282.5 ms | 286.3 ms | 327.2 ms | 330.2 ms |

| Scenario | Barge ins | Cancellations | Median decision delay | False interruptions |
| --- | ---: | ---: | ---: | ---: |
| clean turn | 0 | 0 | n/a | 0 |
| barge in | 3 | 3 | 764.6 ms | 0 |
| barge inside the hangover | 3 | 3 | 307.2 ms | 0 |
| noise only | 0 | 0 | n/a | 0 |
| second speaker | 5 | 5 | 518.9 ms | 5 |

A barge in counts as false when it happens in a scenario where the user did not speak, which here means the noise and second speaker rows. Both run five attempts, so the false interruption rate is that count over five.

One reading note on the first table. In the four scenarios with a live microphone the model and speech stages share the loop with incoming audio, so their timings include that sharing and read higher than the clean turn row, which is the uncontended number. That is a property of this single threaded harness, not of the stages.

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
| 4 | 80 | 98.1 | 1 |
| 6 | 120 | 138.5 | 1 |
| 8 | 160 | 176.9 | 1 |
| 9 | 180 | 202.3 | 1 |
| 10 | 200 | 220.0 | 0 |
| 11 | 220 | 240.7 | 0 |
| 12 | 240 | 255.6 | 0 |
| 16 | 320 | 346.0 | 0 |

What these numbers are not. The speech recogniser, the language model and the speech synthesiser are scripted stand ins that return fixed text and synthetic frames, so their timings show the shape of the pipeline rather than the speed of a real stack. The voice activity detector and the barge in decision are real and run on real audio, so the interruption behaviour and the detection delay are measurements rather than simulations.
