CREATE VIEW main_process_threads AS
SELECT thread.*
FROM thread
WHERE upid IN main_process;

CREATE VIEW main_process_thread_slices AS
SELECT thread_state.utid, thread_state.ts, thread_state.dur, thread_state.state
FROM thread_state
         JOIN thread USING (utid)
WHERE upid IN main_process;

CREATE
VIRTUAL TABLE scope_thread_slices USING SPAN_JOIN(main_process_thread_slices PARTITIONED utid, scope);

CREATE VIEW scope_main_thread_slices AS
SELECT *
FROM scope_thread_slices
WHERE utid IN main_thread;

CREATE VIEW scope_main_thread_slices_sum AS
SELECT scope_main_thread_slices.state AS state, CAST(SUM(scope_main_thread_slices.dur) / 1e6 AS FLOAT) AS state_dur_ms
FROM scope_main_thread_slices
GROUP BY state;

CREATE VIEW sp_sched AS
SELECT ts, dur, cpu, sched.utid, args.string_value AS name
FROM sched
         JOIN raw USING (ts, cpu)
         JOIN args USING (arg_set_id)
WHERE args.key = "next_comm";

CREATE
VIRTUAL TABLE scope_sched USING SPAN_JOIN(scope, sp_sched PARTITIONED cpu);

CREATE VIEW scope_meituan_process_sched AS
SELECT main_process_threads.tid  AS tid,
       main_process_threads.utid AS utid,
       scope_sched.name          AS name,
       scope_sched.dur           AS dur
FROM main_process_threads
         JOIN scope_sched USING (utid);

CREATE VIEW scope_sched_total AS
SELECT SUM(dur) AS sched_time
FROM scope_meituan_process_sched;

CREATE VIEW thread_cpu_sched AS
SELECT utid,
       tid,
       name                                       AS name,
       CAST(SUM(dur) / 1e6 AS FLOAT)              AS cpu_time_ms,
       CAST(SUM(dur) AS FLOAT) / sched_time * 1e2 AS cpu_time_percentage
FROM scope_meituan_process_sched
         JOIN scope_sched_total
GROUP BY name
ORDER BY cpu_time_ms DESC;

CREATE VIEW base_info_output AS
SELECT BaseInfo(
               'thread_info', ThreadList(
                'thread_info', (
                    SELECT RepeatedField(ThreadInfo(
                            'Unique_Thread_ID', utid,
                            'Real_Thread_ID', tid,
                            'Thread_Name', name,
                            'CPU_Time', cpu_time_ms,
                            'CPU_Time_Percentage', cpu_time_percentage))
                    FROM thread_cpu_sched)
            ),
               'main_thread_slice_sum', Summary(
                       'Startup_Time', (SELECT CAST(SUM(dur) / 1e6 AS FLOAT) FROM scope),
                       'state_info', (SELECT RepeatedField(
                                                     StateInfo('State_Name', state,
                                                               'State_Time', state_dur_ms))
                                      FROM scope_main_thread_slices_sum)
                   )
           );