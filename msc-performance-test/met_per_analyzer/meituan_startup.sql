CREATE VIEW main_process AS
SELECT process.upid
FROM slice
         JOIN process_track ON slice.track_id = process_track.id
         JOIN process USING (upid)
WHERE slice.name = "MtTrace-T1";

CREATE VIEW scope AS
SELECT ts, dur, name AS stage
FROM slice
WHERE name = "MtTrace-T1"
   OR name = "MtTrace-T2" AND dur > 0;

CREATE VIEW main_thread AS
SELECT thread.utid
FROM slice
         JOIN thread_track ON slice.track_id = thread_track.id
         JOIN thread USING (utid)
WHERE slice.name = "bindApplication"
  AND upid IN main_process;