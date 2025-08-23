CREATE VIEW jarvis_slice AS
SELECT slice.name, slice.ts, slice.dur, thread_track.utid
FROM slice
         JOIN thread_track ON slice.track_id = thread_track.id
WHERE slice.name LIKE "J#%"
  AND dur > 0;

CREATE
VIRTUAL TABLE scope_jarvis USING SPAN_JOIN(scope, jarvis_slice PARTITIONED utid);

CREATE
VIRTUAL TABLE scope_jarvis_slices USING SPAN_JOIN(scope_jarvis PARTITIONED utid, main_process_thread_slices PARTITIONED utid);

CREATE VIEW jarvis_sum AS
SELECT name, state, SUM(dur) / 1e6 AS sum FROM scope_jarvis_slices GROUP BY name, state ORDER BY name, state DESC;

CREATE VIEW jarvis_sum_Running AS
SELECT name, sum AS Running_sum
FROM jarvis_sum
WHERE state = "Running";

CREATE VIEW jarvis_sum_S AS
SELECT name, sum AS S_sum
FROM jarvis_sum
WHERE state = "S";

CREATE VIEW jarvis_sum_D AS
SELECT name, sum AS D_sum
FROM jarvis_sum
WHERE state = "D";

CREATE VIEW jarvis_thread_sum AS
SELECT name, COUNT(*) AS freq, SUM(sum) AS sum FROM jarvis_sum GROUP BY name ORDER BY sum DESC;

CREATE VIEW jarvis_result AS
SELECT *
FROM jarvis_thread_sum
         LEFT JOIN jarvis_sum_Running USING (name)
         LEFT JOIN jarvis_sum_S USING (name)
         LEFT JOIN jarvis_sum_D USING (name);

CREATE VIEW jarvis_info_output AS
SELECT RepeatedField(
               JarvisMethod('Name', name,
                            'Frequency', freq,
                            'Total_Time', sum,
                            'Running_Time', Running_sum,
                            'S_Time', S_sum,
                            'D_Time', D_sum))
FROM jarvis_result;
