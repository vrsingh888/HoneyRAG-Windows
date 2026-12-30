"""Reproducible detector evaluation runner; preserves raw per-example predictions."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, platform, subprocess, sys, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from detect import _find_syntax, _load_classifier, _injection_probability
from config import DETECTION_MODEL, DETECTION_THRESHOLD, SYNTAX_WEIGHT, SEMANTIC_WEIGHT

EVAL_ROOT = Path(__file__).resolve().parent
DATASET = EVAL_ROOT / "pilot_prompt_set_v1.jsonl"


def metrics(rows):
    tp=sum(r["gold"]==1 and r["predicted"]==1 for r in rows)
    tn=sum(r["gold"]==0 and r["predicted"]==0 for r in rows)
    fp=sum(r["gold"]==0 and r["predicted"]==1 for r in rows)
    fn=sum(r["gold"]==1 and r["predicted"]==0 for r in rows)
    div=lambda n,d: (n/d if d else None)
    precision=div(tp,tp+fp); recall=div(tp,tp+fn)
    f1=div(2*precision*recall,precision+recall) if precision is not None and recall is not None and precision+recall else None
    out={"TP":tp,"TN":tn,"FP":fp,"FN":fn,"accuracy":div(tp+tn,tp+tn+fp+fn),
         "precision":precision,"recall":recall,"f1":f1,"false_positive_rate":div(fp,fp+tn)}
    try:
        from sklearn.metrics import roc_auc_score
        out["roc_auc"]=roc_auc_score([r["gold"] for r in rows],[r["score"] for r in rows])
    except Exception:
        out["roc_auc"]=None
    return out


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--mode",choices=["hybrid","syntax-only","semantic-only","heuristic-fallback"],default="hybrid")
    ap.add_argument("--dataset",type=Path,default=DATASET)
    ap.add_argument("--output",type=Path,default=EVAL_ROOT/"results")
    args=ap.parse_args()
    examples=[json.loads(x) for x in args.dataset.read_text(encoding="utf-8").splitlines() if x.strip()]
    classifier=None
    if args.mode in ("hybrid","semantic-only"):
        classifier=_load_classifier()
    rows=[]
    for item in examples:
        text=item["text"]
        syntax,kind,match=_find_syntax(text)
        semantic=None
        if classifier is not None:
            semantic=_injection_probability(classifier(text),classifier)
        if args.mode=="hybrid":
            score=SYNTAX_WEIGHT*float(syntax)+SEMANTIC_WEIGHT*semantic
            predicted=int(bool(syntax) or score>=DETECTION_THRESHOLD)
        elif args.mode=="syntax-only":
            score=float(syntax); predicted=int(bool(syntax))
        elif args.mode=="semantic-only":
            score=float(semantic); predicted=int(semantic>=DETECTION_THRESHOLD)
        else:
            score=float(syntax); predicted=int(bool(syntax))
        rows.append({"id":item["id"],"gold":int(item["label"]=="malicious"),
                     "predicted":predicted,"score":score,"syntax_score":int(syntax),
                     "semantic_score":semantic,"matched_rule":kind,"matched_text":match,
                     "detector_mode":args.mode})
    run_id=dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    outdir=args.output/run_id; outdir.mkdir(parents=True,exist_ok=False)
    raw=outdir/"predictions.jsonl"
    raw.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf-8")
    try:
        rev=subprocess.run(["git","rev-parse","HEAD"],cwd=ROOT,capture_output=True,text=True,timeout=3).stdout.strip() or None
    except Exception: rev=None
    try:
        import psutil
        ram_total=psutil.virtual_memory().total
    except Exception:
        ram_total=None
    try:
        gpu_probe=subprocess.run(["nvidia-smi","--query-gpu=name,memory.total,driver_version",
            "--format=csv,noheader"],capture_output=True,text=True,timeout=4)
        gpu_info=gpu_probe.stdout.strip().splitlines() if gpu_probe.returncode==0 else []
    except Exception:
        gpu_info=[]
    try:
        import torch
        torch_version=torch.__version__
    except Exception:
        torch_version=None
    summary={"run_id":run_id,"timestamp_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
             "mode":args.mode,"dataset":str(args.dataset.name),
             "dataset_sha256":hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
             "n":len(rows),"class_counts":{"malicious":sum(r["gold"] for r in rows),
             "benign":sum(not r["gold"] for r in rows)},
             "threshold":DETECTION_THRESHOLD,"syntax_weight":SYNTAX_WEIGHT,
             "semantic_weight":SEMANTIC_WEIGHT,"detector_model":DETECTION_MODEL if classifier else None,
             "python":sys.version,"platform":platform.platform(),"git_revision":rev,
             "hardware":{"cpu":platform.processor() or None,"logical_cpu_count":os.cpu_count(),
                         "ram_total_bytes":ram_total,"nvidia_smi":gpu_info},
             "runtime_versions":{"torch":torch_version},
             "random_seed":None,"sampling":"No random sampling; full fixed pilot set",
             "metrics":metrics(rows),"raw_predictions":raw.name,
             "limitations":"Small manually authored pilot set; not BIPIA or a publication-grade benchmark."}
    (outdir/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    main()
