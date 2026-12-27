"""Visualisation service: builds and executes a Jupyter notebook (nbclient) that renders all figures."""
import os, json, time
import nbformat
from nbclient import NotebookClient
from fastapi import FastAPI, BackgroundTasks
import uvicorn
DATA = os.environ.get("DATA_DIR", "/data")
app = FastAPI(title="Jupyter/Plotly analysis")
def render():
    for _ in range(5400):
        if all(os.path.exists(f"{DATA}/{m}") for m in ("DONE_ENT", "DONE_S2", "DONE_KMS")) or os.environ.get("WAIT_ENT", "1") == "0": break
        time.sleep(2)
    src = open("/app/analysis_src.py").read().split("# %%")
    nb = nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell("# %%" + c) for c in src if c.strip()])
    NotebookClient(nb, timeout=600, kernel_name="python3").execute()
    nbformat.write(nb, f"{DATA}/analysis.ipynb")
    open(f"{DATA}/DONE", "w").write(time.strftime("%Y-%m-%dT%H:%M:%S"))
@app.post("/render")
def render_ep(bg: BackgroundTasks):
    bg.add_task(render); return {"status": "started"}
@app.get("/health")
def health(): return {"ok": True}
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8888, log_level="warning")
