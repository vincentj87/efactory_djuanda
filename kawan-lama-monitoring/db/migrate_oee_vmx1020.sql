-- Native OEE table for the real VMX1020 CNC.
--
-- Same shape as the plant's existing public.oee_vmc1160 so the two real CNCs
-- share one footprint. Populated by collector/oee_vmx1020.py, which reads the
-- A/P inputs from public.loggingtable_vmx1020 and the Q input (OK/NG parts)
-- from public.loggingtable_mitutoyo_cmm. Idempotent.
CREATE TABLE IF NOT EXISTS public.oee_vmx1020 (
    time         timestamp without time zone PRIMARY KEY,
    availability numeric(10,4),
    performance  numeric(10,4),
    quality      numeric(10,4),
    oee          numeric(10,4)
);
