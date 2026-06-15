"""
Real (live-data) collectors — one program per machine.

Each module here is launched as its own process, e.g.::

    python -m collector.real.mazak_vcn530
    python -m collector.real.mitutoyo_cmm

so a fault in one machine's collector never stops the others.

STATUS
------
- ``mitutoyo_cmm`` is fully implemented (MTConnect — the real source exists).
- Every other module is STRUCTURE ONLY: the DB wiring and run loop are in place,
  but ``read_source()`` is a stub because the machine's real data source has not
  been provided yet. Implement ``read_source()`` and flip ``_SOURCE_IMPLEMENTED``
  to ``True`` in that module to bring it live. See COLLECTORS.md.
"""
