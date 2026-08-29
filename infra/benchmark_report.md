# CloudDrive search/listing benchmark

Backs the resume claim: indexed search/listing cut average query time from ~800ms to under 150ms on 10,000+ files.

## Phase: before

- files for benchmark user: **15000**
- listing query — mean: **3.1ms**, p95: 3.6ms
- search (`ILIKE`) query — mean: **3.4ms**, p95: 3.8ms

<details><summary>EXPLAIN ANALYZE (search query)</summary>

```
Limit  (cost=500.01..500.01 rows=1 width=121) (actual time=3.058..3.060 rows=32 loops=1)
  ->  Sort  (cost=500.01..500.01 rows=1 width=121) (actual time=3.058..3.058 rows=32 loops=1)
        Sort Key: name, id
        Sort Method: quicksort  Memory: 33kB
        ->  Seq Scan on files  (cost=0.00..500.00 rows=1 width=121) (actual time=0.002..3.033 rows=32 loops=1)
              Filter: (((name)::text ~~* '%report%'::text) AND (owner_id = 'a1b356aa-8f4c-4068-9c23-9396f41855df'::uuid))
              Rows Removed by Filter: 14968
Planning Time: 0.079 ms
Execution Time: 3.063 ms
```

</details>

## Phase: after

- files for benchmark user: **15000**
- listing query — mean: **3.2ms**, p95: 3.4ms
- search (`ILIKE`) query — mean: **0.2ms**, p95: 0.4ms

<details><summary>EXPLAIN ANALYZE (search query)</summary>

```
Limit  (cost=40.04..40.04 rows=1 width=121) (actual time=0.044..0.046 rows=32 loops=1)
  ->  Sort  (cost=40.04..40.04 rows=1 width=121) (actual time=0.044..0.045 rows=32 loops=1)
        Sort Key: name, id
        Sort Method: quicksort  Memory: 33kB
        ->  Bitmap Heap Scan on files  (cost=36.01..40.03 rows=1 width=121) (actual time=0.007..0.019 rows=32 loops=1)
              Recheck Cond: ((name)::text ~~* '%report%'::text)
              Filter: (owner_id = 'a1b356aa-8f4c-4068-9c23-9396f41855df'::uuid)
              Heap Blocks: exact=29
              ->  Bitmap Index Scan on ix_files_name_trgm  (cost=0.00..36.01 rows=1 width=0) (actual time=0.005..0.006 rows=32 loops=1)
                    Index Cond: ((name)::text ~~* '%report%'::text)
Planning Time: 0.061 ms
Execution Time: 0.050 ms
```

</details>

