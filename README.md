# Decision Tree: BlueHealer Hospital Targeting Tool

Data analytics final project.

A decision tool that helps BlueHealer choose which type of hospital to approach first.
It solves a two-stage decision tree (adoption, then profit) and compares four decision
methods: risk neutral (EMV), maximax, maximin and minimax regret. A Monte Carlo
simulation shows the spread of results for a whole sales campaign.

## Files

- `index.html` : the website
- `model.py` : the model in Python. The website runs this file in the browser (via Pyodide)
- `assets/` : logo and device images

## Run the model on its own

```
python model.py
python model.py --n 25
```

Example numbers are the team's estimates. Logo and device images belong to BlueHealer Inc.
