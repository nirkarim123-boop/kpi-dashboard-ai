# Store KPI Dashboard with AI Assistant (Streamlit + Gemini)

E-Commerce Systems (EC-B3) – Session 9, Task 2 and Task 3.

## Features

- **KPI dashboard** (from Task 1): yesterday's revenue, orders and average order value, a 30-day revenue line chart, a revenue-by-category bar chart and a region filter.
- **AI assistant chat:** ask questions such as
  - "What was the revenue in the last 30 days?"
  - "Show me the revenue of the previous week by region."
  - "Which product category sold best this month?"

## How the AI assistant works (function calling)

1. The user's question is sent to Google Gemini through the Gemini API.
2. Gemini does not calculate numbers itself. It decides to call the Python function `get_revenue(period, group_by, region, category, ...)`.
3. `data.py` calculates the exact figures with pandas.
4. Gemini writes the answer, and the app also shows the exact data as a table and a chart.

The chat history is stored in `st.session_state`, so follow-up questions work.

## API key security (Task 3)

- The API key is **not** in the source code or in this repository.
- On Streamlit Community Cloud it is stored in **App settings → Secrets** and read with `st.secrets["GEMINI_API_KEY"]`.
- For local use it goes into `.streamlit/secrets.toml`, which is listed in `.gitignore`.
- `secrets.toml.example` only contains a placeholder.

## Run locally

```bash
pip install -r requirements.txt
mkdir .streamlit
cp secrets.toml.example .streamlit/secrets.toml   # then insert your real key
streamlit run app.py
```

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit app: dashboard and AI chat |
| `data.py` | Loads the data and calculates revenue with pandas (used by the dashboard and the AI tool) |
| `generate_data.py` / `orders.csv` | AI-generated dummy data (1,669 order lines) |
| `requirements.txt` | Python dependencies |
| `.gitignore` | Prevents secrets from being uploaded |
| `secrets.toml.example` | Template without a real key |
