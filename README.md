# HeartyMeals (HeartyFlow)

Meal-prep business management app — recipe costing, orders, inventory, reports, and menu profitability.

## Run locally

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\streamlit run app.py
```

Open http://localhost:8501

## Deploy on Streamlit Cloud

1. Connect this GitHub repo at [share.streamlit.io](https://share.streamlit.io)
2. Main file: `app.py`
3. Python 3.11+

The bundled `database/heartyflow.db` includes demo recipes and inventory data.