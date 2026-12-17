# V0.8 GUI development

Run `python gui_app.py` on a desktop with Tk installed. Importing the module does not open a window. Batch B adds immutable demo rows, overview counts, and task/station tables. All displayed data is simulated. No real data, network, credentials, paid API or task execution is connected. Headless tests cover data and labels, not desktop rendering. V0.7 RC19 is the provisional branch base; its release gate remains independent.

Batch C adds simulated role, account and history rows. Unknown quota is explicitly unknown, not zero. No collaboration execution or real credentials are connected.

Batch D introduces a strict read-only projection of coordinator reports. It does not open a database or connect the GUI to live data; station liveness remains unknown without a trusted clock.

Batch E adds a synchronous read-only refresh boundary. Failed reads retain the last validated view explicitly marked STALE, or UNAVAILABLE with no data. No demo fallback or exception text. Reader must be trusted; GUI wiring and asynchronous timeout are pending.
