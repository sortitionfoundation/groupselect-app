# groupselect-engine

The GroupSelect application logic, written so that it runs unchanged under
plain CPython (pytest) and inside Pyodide in a Web Worker. The UI talks to it
only through the RPC methods and view models registered in
`groupselect_engine.api`.

See `../docs/` for the project file format, preserved quirks and decisions.
