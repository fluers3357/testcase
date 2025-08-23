CREATE VIEW ipc_slice AS SELECT slice.ts, slice.id, slice.dur, thread_track.utid, tid FROM slice JOIN thread_track ON slice.track_id = thread_track.id JOIN thread USING(utid) WHERE slice.name = "binder transaction" AND dur > 0 AND upid IN main_process;

CREATE VIRTUAL TABLE thread_ipc USING SPAN_JOIN(scope_sched PARTITIONED utid, ipc_slice PARTITIONED utid);

CREATE VIEW ipc_list AS SELECT DISTINCT id, name FROM thread_ipc;

CREATE VIRTUAL TABLE scope_ipc USING SPAN_JOIN(scope, ipc_slice PARTITIONED utid);

CREATE VIEW ipc_overview AS SELECT SUM(dur)/1e6 AS sum, COUNT(DISTINCT id) AS freq FROM scope_ipc;

CREATE VIEW ipc_info AS SELECT SUM(dur)/1e6 AS sum, COUNT(DISTINCT id) AS freq, name FROM scope_ipc JOIN ipc_list USING(id) GROUP BY name ORDER BY sum DESC;

CREATE VIEW ipc_info_output AS
SELECT IpcInfo('sum', sum,
		'freq', freq,
		'thread_info', (SELECT RepeatedField(IpcThreadInfo('freq', freq,
							'sum', sum, 
							'name', name)) FROM ipc_info)
		)
FROM ipc_overview;
