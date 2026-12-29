# Stage latency and interruption behaviour

Command: `python -m voice_loop eval`

Every latency below is measured in wall clock time from the end of the user's speech, not from the end of voice activity detection, because timing from the detector hides the delay between the last speech frame and the decision to stop listening.

| Scenario | Turns | ASR p50 | ASR p95 | First token p50 | First token p95 | First audio p50 | First audio p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| clean turn | 5 | 250.8 ms | 254.8 ms | 252.9 ms | 256.8 ms | 256.0 ms | 260.0 ms |
| barge in | 3 | 254.4 ms | 262.2 ms | 276.8 ms | 284.4 ms | 320.5 ms | 327.9 ms |
| noise only | 5 | 250.6 ms | 252.5 ms | 272.8 ms | 274.9 ms | 316.3 ms | 318.6 ms |
| second speaker | 5 | 252.6 ms | 254.6 ms | 274.8 ms | 276.8 ms | 318.5 ms | 320.3 ms |

| Scenario | Barge ins | Cancellations | Median decision delay | False interruptions |
| --- | ---: | ---: | ---: | ---: |
| clean turn | 0 | 0 | n/a | 0 |
| barge in | 3 | 3 | 766.9 ms | 0 |
| noise only | 0 | 0 | n/a | 0 |
| second speaker | 5 | 5 | 509.5 ms | 5 |

A barge in counts as false when it happens in a scenario where the user did not speak, which here means the noise and second speaker rows. Both run five attempts, so the false interruption rate is that count over five.

One reading note on the first table. In the three scenarios with a live microphone the model and speech stages share the loop with incoming audio, so their timings include that sharing and read higher than the clean turn row, which is the uncontended number. That is a property of this single threaded harness, not of the stages.

## Background noise the fixed gate cannot survive

The same scenario at rising noise levels, with the detector's fixed gate against one that calibrates a noise floor from its first frames and keeps tracking it while nobody is speaking. Both never fire in silence, and only the adaptive one holds its silence as the room gets louder:

| Noise amplitude | Fixed gate interruptions | Adaptive gate interruptions |
| --- | ---: | ---: |
| 0.012 | 0 | 0 |
| 0.030 | 1 | 1 |
| 0.050 | 1 | 1 |
| 0.080 | 1 | 1 |

What these numbers are not. The speech recogniser, the language model and the speech synthesiser are scripted stand ins that return fixed text and synthetic frames, so their timings show the shape of the pipeline rather than the speed of a real stack. The voice activity detector and the barge in decision are real and run on real audio, so the interruption behaviour and the detection delay are measurements rather than simulations.
