"""Auditable predicates over measured events, not symptom-name classification.
Each rule cites its input observations. Full capture and ordering are checked by the caller.
"""
def additional_findings(group,complete,add):
    lookup={e['event_id']:e for e in group}
    for e in group:
        a=e['attributes'];parents=[lookup[x] for x in e['parent_event_ids'] if x in lookup];kind=e['kind']
        def emit(code,boundary,support,required,test,extra=()):
            missing=list(extra)+([] if complete(*required) else ['complete '+ '/'.join(required)+' capture'])
            add(code,boundary,support,missing,test)
        if kind=='sample_mapping' and a.get('source_samples',0)>0 and a.get('missing_samples',0)>0:
            where=a.get('loss_position');code={'leading':'late_segmentation','trailing':'early_segmentation','chunk_edges':'conversion_sample_loss'}.get(where,'audio_sample_loss')
            emit(code,'B',parents+[e],('A','B'),'Replay original source intervals with segmentation disabled or continuous conversion',[] if parents and a.get('lineage_verified') is True else ['original sample lineage'])
        if kind=='payload_inspection' and a.get('decoder_verified') is True:
            failures={'rate_matches':'declared_rate_mismatch','codec_matches':'declared_codec_mismatch','serialization_valid':'payload_serialization'}
            for attr,code in failures.items():
                if a.get(attr) is False:emit(code,'B',parents+[e],('B',),'Decode retained exact B with the independent known-format control',[] if parents else ['exact retained B bytes'])
        if kind=='reference_comparison' and a.get('reference_reviewed') is True and a.get('word_errors',0)>0:
            emit('recognition_reference_mismatch','C',parents+[e],('B','C'),'Compare intact B and reviewed words; separate model, configuration and delivery',[] if a.get('input_lineage_verified') and parents else ['exact B and provider event linkage'])
        if kind=='session_configuration' and a.get('language_supported') is False:
            emit('language_configuration','C',[e],('C',),'Replay reviewed code-switching sample under one allowed language setting')
        if kind=='signal_reference' and a.get('reviewed_no_speech') is True and a.get('rms',1)<0.001 and a.get('transcript_tokens',0)>0:
            emit('no_speech_transcription','C',parents+[e],('B','C'),'Check original unfiltered audio and compare no-VAD local transcription',[] if parents else ['B sample provenance'])
        if kind=='response_committed' and a.get('repeated_question') is True and a.get('input_matches_final') is True and a.get('state_expected_advance') is True:
            emit('conversation_state','E',parents+[e],('C','D','E'),'Replay the same correct committed input with prior context and state transitions',[] if any(p['boundary']=='D' for p in parents) else ['actual D input'])
        if kind=='turn_assignment' and a.get('expected_turn') is not None and a.get('assigned_turn')!=a['expected_turn']:
            emit('turn_assignment','D',parents+[e],('C','D'),'Replay duplicate/late final with idempotency and turn ownership controls',[] if parents else ['originating final event'])
        if kind=='buffer_ownership' and a.get('expected_payload_sha256') and a.get('actual_payload_sha256') and a['expected_payload_sha256']!=a['actual_payload_sha256']:
            emit('buffer_isolation','B',parents+[e],('A','B'),'Interleave two known signals with immutable per-session buffers',[] if parents else ['original buffer checksum'])
        if kind=='worker_dequeue' and a.get('queued_ms',0)>a.get('budget_ms',float('inf')) and a.get('queue_depth',0)>0:
            emit('local_queue_delay','B',parents+[e],('B',),'Compare identical local load with queue-depth and same-clock enqueue/dequeue timing',[] if parents else ['enqueue event'])
        if kind=='provider_error' and a.get('status_code')==429 and a.get('documented_protocol') is True:
            emit('provider_throttling',e['boundary'],[e],(e['boundary'],),'Check documented rate limits and retry schedule; do not originate calls')
        if kind=='call_status' and a.get('state')=='no_answer' and a.get('dial_observed') is True:
            emit('call_not_answered','A',[e],('A',),'Inspect dial/ring/timeout ownership; no ASR conclusion')
        if kind=='signal_measurement' and a.get('clipped_fraction',0)>0.05:
            emit('input_signal_degraded','A',[e],('A',),'Compare authorized upstream original; device/carrier attribution remains unknown')
        if kind=='stream_resumed' and a.get('missing_source_samples',0)>0 and a.get('previous_stream_id')!=e['stream_id']:
            emit('reconnect_audio_loss','B',[e],('A','B'),'Replay reconnect with source sample ledger; compare retained pending chunks')
        if kind=='output_closed' and a.get('generated_chunks',0)>a.get('submitted_chunks',0) and a.get('cancelled') is False:
            emit('output_submission_gap','E',parents+[e],('E',),'Replay generated output into mock carrier with submission accounting',[] if parents else ['generated audio event'])
        if kind=='playback_mark' and any(p['kind']=='playback_clear' for p in parents):
            emit('cleared_playback_not_heard','E',parents+[e],('E',),'Distinguish clear acknowledgement from actual user-side recording')
        if kind=='generation_cancelled' and a.get('active_generation') is not None and a.get('cancelled_generation')!=a['active_generation']:
            emit('interruption_generation','E',[e],('D','E'),'Replay barge-in with scoped generation ownership')
        if kind=='postcall_job' and a.get('state')=='failed' and a.get('call_completed') is True:
            emit('postcall_processing','E',[e],('E',),'Replay synthetic post-call persistence independently of live media')
        if kind=='capture_health' and (a.get('dropped_events',0)>0 or a.get('collector_connected') is False):
            emit('capture_incomplete','SYSTEM',[e],(),'Recover collector accounting before attributing absent application events',['diagnostic capture lost events'])
        if kind=='native_session' and a.get('independent_text_commit') is False:
            emit('native_internal_opacity','C',[e],(),'Use exposed native events only; independent ASR/LLM boundary is unobserved',['opaque native internals'])
        if kind=='protocol_observation' and a.get('supported') is False:
            emit('unsupported_protocol',e['boundary'],[e],(),'Retain original locally and add a versioned documented parser',['supported protocol adapter'])
