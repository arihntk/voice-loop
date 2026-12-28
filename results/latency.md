# Stage latency and interruption behaviour

Command: `python -m voice_loop eval`

Every latency below is measured in wall clock time from the end of the user's speech, not from the end of voice activity detection, because timing from the detector hides the delay between the last speech frame and the decision to stop listening.

| Scenario | Turns | ASR p50 | ASR p95 | First token p50 | First token p95 | First audio p50 | First audio p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| clean turn | 5 | 6.9 ms | 8.6 ms | 9.0 ms | 10.7 ms | 12.2 ms | 13.8 ms |
| barge in | 3 | 4.6 ms | 5.2 ms | 26.8 ms | 27.5 ms | 70.3 ms | 70.9 ms |
| noise only | 5 | 6.9 ms | 7.3 ms | 29.2 ms | 29.5 ms | 72.6 ms | 72.8 ms |
| second speaker | 5 | 7.3 ms | 7.8 ms | 29.5 ms | 30.1 ms | 73.0 ms | 73.6 ms |

| Scenario | Barge ins | Cancellations | Median decision delay | False interruptions |
| --- | ---: | ---: | ---: | ---: |
| clean turn | 0 | 0 | n/a | 0 |
| barge in | 3 | 3 | 90.4 ms | 0 |
| noise only | 0 | 0 | n/a | 0 |
| second speaker | 5 | 5 | 156.6 ms | 5 |

A barge in counts as false when it happens in a scenario where the user did not speak, which here means the noise and second speaker rows. Both run five attempts, so the false interruption rate is that count over five.

One reading note on the first table. In the three scenarios with a live microphone the model and speech stages share the loop with incoming audio, so their timings include that sharing and read higher than the clean turn row, which is the uncontended number. That is a property of this single threaded harness, not of the stages.

## Background noise the fixed gate cannot survive

The same scenario at rising noise levels, with the detector's fixed gate against one that calibrates a noise floor from its first frames and keeps tracking it while nobody is speaking. Both never fire in silence, and only the adaptive one holds its silence as the room gets louder:

| Noise amplitude | Fixed gate interruptions | Adaptive gate interruptions |
| --- | ---: | ---: |
| 0.012 | 0 | 0 |
| 0.030 | 1 | 0 |
| 0.050 | 1 | 0 |
| 0.080 | 1 | 0 |

What these numbers are not. The speech recogniser, the language model and the speech synthesiser are scripted stand ins that return fixed text and synthetic frames, so their timings show the shape of the pipeline rather than the speed of a real stack. The voice activity detector and the barge in decision are real and run on real audio, so the interruption behaviour and the detection delay are measurements rather than simulations.
