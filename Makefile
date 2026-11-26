.PHONY: run test seed clean

run:
	PYTHONPATH=src python -m sprintforge

test:
	PYTHONPATH=src python -m unittest discover -s tests -v

seed:
	PYTHONPATH=src python scripts/seed.py

clean:
	python -c "from pathlib import Path; [p.unlink() for p in Path('.').rglob('*.pyc')]"

