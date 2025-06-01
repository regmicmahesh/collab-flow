# CollabFlow

A collaborative workflow engine for teams. Built with Python (FastAPI).

## Development

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn src.main:app --reload
```

## Testing

```bash
pytest --cov=src tests/
```

## Contributing

**Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening any PR.** PRs that don't follow
the guidelines will be closed without review.
