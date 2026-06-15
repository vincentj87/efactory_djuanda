"""
OEE computation job — runs ~every 60s. (Step 7)

Availability = run_time / planned_time
Performance  = (ideal_cycle_time * good_count) / run_time
Quality      = good / total
OEE          = A * P * Q

planned_time and ideal_cycle_time come from machines.config jsonb.
Writes one row to efactory.oee_intervals per machine per minute.
"""
# TODO Step 7
