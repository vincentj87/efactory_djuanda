-- Seed dummy OEE history for the Feeler VMX1020 into public.oee_vmx1020.
--
-- Fills the LAST 6 DAYS (today-6 .. today-1) with one sample every 15 minutes
-- across the shift window (08:00-19:45). Values vary day to day and dip around
-- the lunch hour so the per-day history on the floor page looks realistic.
-- OEE = Availability * Performance * Quality (the same formula the real job uses).
--
-- Idempotent: ON CONFLICT (time) DO NOTHING leaves any existing rows (e.g. the
-- live data the collector already wrote for today) untouched.
--
-- Run: psql -U postgres -d MitsubishiDB -f db/seed_oee_vmx1020_history.sql

INSERT INTO public.oee_vmx1020 (time, availability, performance, quality, oee)
SELECT t, a, p, q, round(a * p * q, 4)
FROM (
  SELECT
    g.t,
    -- Availability: ~72-90%, with a clear dip during the 12:00 lunch hour.
    round(LEAST(0.99, GREATEST(0.45,
      0.74 + 0.16 * random()
           - CASE WHEN extract(hour FROM g.t) = 12 THEN 0.30 ELSE 0 END))::numeric, 4) AS a,
    -- Performance: ~78-94%.
    round(LEAST(0.99, GREATEST(0.55, 0.78 + 0.16 * random()))::numeric, 4) AS p,
    -- Quality: ~90-99%.
    round(LEAST(1.00, GREATEST(0.82, 0.90 + 0.09 * random()))::numeric, 4) AS q
  FROM generate_series(
         date_trunc('day', now()) - interval '6 days',
         date_trunc('day', now()) - interval '1 day' + interval '23 hours 45 minutes',
         interval '15 minutes'
       ) AS g(t)
  WHERE extract(hour FROM g.t) BETWEEN 8 AND 19   -- shift window each day
) s
ON CONFLICT (time) DO NOTHING;
