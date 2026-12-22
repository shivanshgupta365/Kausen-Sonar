# Upstream inspection — 12 November 2026

Documentation is current reference, not evidence of the incident's deployed protocol. No upstream source was collected for training.

| Component | Inspected primary source / version | Decision and limitations |
|---|---|---|
| FFmpeg | https://ffmpeg.org/ffmpeg.html ; installed 8.1.2, Apple clang build, GPL enabled | Execute local ffprobe/ffmpeg with file/pipe protocol allowlist, network-denying macOS sandbox, timeout and output limits. Immutable originals, bounded derived PCM. Build license varies; this binary reports GPL configuration. No binary redistributed. |
| whisper.cpp | https://github.com/ggml-org/whisper.cpp ; LICENSE at v1.8.3 (MIT) | Installed whisper-cli, CPU mode, explicit local multilingual model only. Model checksum retained. No model selected/downloaded; real ASR remains unvalidated. Model license must be checked independently. |
| JiWER | https://github.com/jitsi/jiwer/tree/v4.0.0 ; Apache-2.0 | Locked 4.0.0; WER/CER and alignment, explicit reviewer, NFC/whitespace normalization. Empty-reference insertion count and Hindi tests. No remote service. |
| Silero | https://github.com/snakers4/silero-vad/tree/v6.2 ; MIT | Optional explicit local ONNX comparator, 8/16 kHz, 256/512 windows and state/context. No downloads or production VAD replacement. Actual model execution blocked until an approved model is supplied. |
| Sarvam | https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/realtime-streaming ; https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/streaming-api | Separate realtime event and legacy data contracts. Unsupported variants are explicit; current documentation cannot identify historical endpoint. |
| Twilio | https://www.twilio.com/docs/voice/media-streams/websocket-messages | Media envelope hash and mark/clear semantics. Mark is never proof of hearing. |
| Vobiz | https://www.vobiz.ai/docs/xml/stream | Direction-specific media declaration; no assumed universal codec. Account connector not enabled. |
| xAI | https://docs.x.ai/developers/model-capabilities/audio/voice | Native speech-to-speech observation; independent text commit opaque. Unknown messages unsupported. |

Default profile: Python deterministic analysis on this 8 GiB Apple Silicon Mac. One optional offline worker; no dashboards. Faster-whisper, Finchvox, Pipecat, Langfuse and OpenTelemetry runtime integration deferred: not required for this custom bridge and no migration authorized. These references have not been validated as integrations. No capacity or Windows/CUDA claim.

Selected package versions are recorded in requirements.lock after installation. No security audit of third-party dependencies is claimed. No raw media is sent to remote providers. Subprocess egress denial was exercised with a socket attempt and failed closed.
