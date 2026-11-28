# First-run failure diagnosis

The initial real M4 execution stopped after 291.397 seconds while writing a classical method stream. The failing path was exactly 260 characters and raised `FileNotFoundError` at Windows `Path.write_bytes`, consistent with the legacy MAX_PATH boundary. Its incomplete staging run, log, and Windows Job receipt are retained under `runs/M4_STAGING_20261125T104147Z_415790f7` and in `execution_records`.

The unchanged harness was rerun with its output parent moved from the nested `runs` subdirectory to the new workspace root, shortening output paths by five characters. It completed with 7,744 passing case records, 704 independently decoded selector envelopes, and no codec-method failures. No algorithm, coordinate, tolerance, selector membership, receipt, or source archive changed between runs.
