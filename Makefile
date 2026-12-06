setup:
	python -m pip install -r requirements.txt
run demo api ui:
	python run.py
test:
	python -m pytest -q
evaluate:
	python -m scripts.evaluate
