"""`chantier board`: the Chantier Board, the server of Chantier Web and Chantier Live (starlette and
uvicorn, pinned in the root pyproject.toml and imported lazily). It reads the record the CLI keeps,
writes only its entries of `board.json` in the git folder, runs the forge reader, and knows no
role."""
