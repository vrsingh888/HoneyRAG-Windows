"""Vesper Sentinel Streamlit UI for the Windows-native HoneyRAG prototype."""
from __future__ import annotations
import json, uuid, shutil, importlib.util
from pathlib import Path
import streamlit as st
import requests
import pandas as pd
from config import OLLAMA_MODEL, OLLAMA_URL, DETECTION_MODEL, EMBEDDING_MODEL, HOST, PORTAL_PORT, DETECTION_THRESHOLD, SYNTAX_WEIGHT, SEMANTIC_WEIGHT, EMBEDDING_DIM, QDRANT_HNSW_M, QDRANT_EF_SEARCH, DOCS_DIR
from router import route_query
from multimodal import process_uploaded_file
from ingest import ingest_folder
from logger import fetch_logs, fetch_honeypot_activity, count_audit_events, count_honeypot_events
from honeystore import list_tokens, list_canary_events, count_canaries, count_canary_uses
from vector_store import collection_info

st.set_page_config(page_title="Vesper Sentinel | HoneyRAG",page_icon="🛡️",layout="wide")
st.markdown("""
<style>
.stApp{background:linear-gradient(140deg,#10131d,#171c2b);color:#edf2fa}
.block-container{max-width:1440px;padding-top:2rem}
[data-testid=stMetric]{background:#1c2432;border:1px solid #303d50;padding:14px;border-radius:12px}
.stChatMessage{background:#1c2432;border:1px solid #303d50;border-radius:12px}
</style>""",unsafe_allow_html=True)

if "session_id" not in st.session_state: st.session_state.session_id="sess-"+uuid.uuid4().hex[:10]
if "messages" not in st.session_state: st.session_state.messages=[]

st.title("🛡️ Vesper Sentinel")
st.caption("HoneyRAG · Windows-native RAG security and cyber-deception research prototype")
col1,col2,col3=st.columns(3)
col1.metric("Detection threshold",f"{DETECTION_THRESHOLD:.2f}")
col2.metric("Vector database","Qdrant Local")
col3.metric("Local LLM",OLLAMA_MODEL)
st.info(f"🍯 Honeypot Trap Login Portal: http://{HOST}:{PORTAL_PORT}/login")

overview_tab, chat_tab, ingest_tab, soc_tab, system_tab=st.tabs(["Overview","Sentinel Chat","Knowledge Ingestion","SOC & Forensics","System Configuration"])
with overview_tab:
    audit_rows=fetch_logs(10000)
    hp_rows=fetch_honeypot_activity(10000)
    canary_rows=list_tokens(10000)
    qdrant_state="Unavailable"
    indexed_count=0
    try:
        qinfo=collection_info()
        qdrant_state="Healthy (local embedded)"
        indexed_count=int(qinfo.get("points_count",0) or 0)
    except Exception as exc:
        qinfo={"error":f"{type(exc).__name__}: {exc}"}
    ollama_state="Unavailable"
    available_models=[]
    try:
        tag_url=OLLAMA_URL.rsplit("/api/generate",1)[0]+"/api/tags"
        tag_response=requests.get(tag_url,timeout=2)
        tag_response.raise_for_status()
        available_models=[m.get("name","") for m in tag_response.json().get("models",[])]
        ollama_state="Available" if any(x==OLLAMA_MODEL or x.startswith(OLLAMA_MODEL+":") for x in available_models) else "API available; configured model missing"
    except Exception:
        pass
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Indexed chunks",indexed_count)
    c2.metric("AI security events",count_audit_events())
    c3.metric("Canaries issued",count_canaries())
    c4.metric("Subsequent canary uses",count_canary_uses())
    st.write({"Qdrant":qdrant_state,"Ollama":ollama_state,"Detector":"Preload/verify with preload_models.bat",
              "Portal":f"http://{HOST}:{PORTAL_PORT}/health"})
    st.subheader("Recent security events")
    st.dataframe(pd.DataFrame(audit_rows[:12]),use_container_width=True,hide_index=True)
    st.subheader("Local processing tool availability")
    st.json({"Tesseract":bool(shutil.which("tesseract")),"FFmpeg":bool(shutil.which("ffmpeg")),
             "FFprobe":bool(shutil.which("ffprobe")),"faster-whisper":bool(importlib.util.find_spec("faster_whisper")),
             "PyMuPDF":bool(importlib.util.find_spec("fitz")),"OpenCV":bool(importlib.util.find_spec("cv2"))})

with chat_tab:
    st.markdown("Ask a normal DFIR question or test a prompt-injection payload. Attachments are extracted and scanned before routing.")
    for item in st.session_state.messages:
        with st.chat_message(item["role"]): st.markdown(item["content"])
    upload=st.file_uploader("Optional evidence attachment",type=["pdf","txt","md","log","py","json","csv","xml","html","yaml","yml",
              "png","jpg","jpeg","webp","bmp","gif","mp3","wav","m4a","ogg","aac","flac",
              "mp4","mov","mkv","avi","webm"])
    prompt=st.chat_input("Ask Vesper Sentinel…")
    if prompt:
        attachment_text=""; attachment_name=None; metadata={}
        if upload is not None:
            try:
                attachment_text,metadata=process_uploaded_file(upload.getvalue(),upload.name)
                attachment_name=upload.name
            except Exception as exc:
                st.error(f"Attachment processing failed: {type(exc).__name__}: {exc}")
        with st.chat_message("user"):
            st.markdown(prompt)
            if attachment_name: st.caption(f"Attachment: {attachment_name}")
        with st.chat_message("assistant"):
            with st.spinner("Inspecting, classifying and routing…"):
                try:
                    result=route_query(prompt,client_ip="127.0.0.1",session_id=st.session_state.session_id,
                                       attachment_text=attachment_text,evidence_id=metadata.get("sha256"),
                                       processing_status=metadata.get("processing_status"))
                    st.markdown(result["answer"])
                    if result["status"]=="ATTACK_CONTAINED":
                        st.warning(f"Deception route selected · Canary reference: {result['canary_token']}")
                        st.caption(f"Copy the synthetic value into the local portal to test the callback: http://{HOST}:{PORTAL_PORT}/login")
                    elif result["status"]=="QUARANTINED_DETECTOR_UNAVAILABLE":
                        st.error("FAIL-CLOSED: detector unavailable; request did not reach the RAG path.")
                    else:
                        st.success("SAFE · routed to legitimate RAG")
                        st.caption(f"LLM status: {result.get('llm_status','unknown')}")
                    det=result["detection"]
                    score_label = f"{result['confidence_score']:.3f}" if result.get("confidence_score") is not None else "unavailable"
                    st.caption(f"Detector: {det['detector_mode']} · fused score: {score_label} · threshold: {det.get('threshold', DETECTION_THRESHOLD):.2f}")
                    with st.expander("Detection components and provenance"):
                        st.json({"syntactic_score":det.get("syntax_score"),
                                 "semantic_probability":det.get("semantic_score"),
                                 "syntax_weight":det.get("syntax_weight",SYNTAX_WEIGHT),
                                 "semantic_weight":det.get("semantic_weight",SEMANTIC_WEIGHT),
                                 "critical_signature_override":det.get("rule_override",False),
                                 "matched_signature":det.get("matched_text"),
                                 "detector_error":det.get("error"),
                                 "attachment_detection":result.get("attachment_detection")})
                    if result['detection']['detector_mode']=='heuristic-fallback':
                        st.warning("DeBERTa was unavailable. This request was classified using explicit rules only; do not use fallback-mode results as neural-model research metrics.")
                    if result["status"]=="SAFE" and not result.get("contexts"):
                        st.info("No knowledge documents are indexed yet. Add documents in the Knowledge Ingestion tab.")
                    elif result["status"]=="SAFE":
                        with st.expander("Retrieved evidence (untrusted; source traceability)"):
                            st.dataframe(pd.DataFrame([{"source":x.get("source"),"score":x.get("score"),
                                "source_id":x.get("metadata",{}).get("source_id"),
                                "chunk_index":x.get("metadata",{}).get("chunk_index"),
                                "page_number":x.get("metadata",{}).get("page_number"),
                                "text":x.get("text")} for x in result.get("contexts",[])]),
                                use_container_width=True,hide_index=True)
                    if attachment_name: st.caption(f"Extracted {len(attachment_text)} characters · {json.dumps(metadata,ensure_ascii=False)[:500]}")
                    st.session_state.messages.append({"role":"user","content":prompt+(f"\n\n_Attachment: {attachment_name}_" if attachment_name else "")})
                    st.session_state.messages.append({"role":"assistant","content":result["answer"]})
                except Exception as exc:
                    st.error(f"Processing failed: {type(exc).__name__}: {exc}")
    if st.button("Clear conversation"): st.session_state.messages=[]; st.rerun()

with ingest_tab:
    st.subheader("Index knowledge documents")
    st.write("Uploaded evidence is treated as untrusted data and scanned before indexing. Only supported formats are accepted.")
    evidence_uploads=st.file_uploader("Upload evidence files",type=["pdf","txt","md","log","py","json","csv","xml","html","yaml","yml",
        "png","jpg","jpeg","webp","bmp","gif","mp3","wav","m4a","ogg","aac","flac","mp4","mov","mkv","avi","webm"],
        accept_multiple_files=True,key="kb_uploads")
    if st.button("Save uploaded evidence to local knowledge folder") and evidence_uploads:
        DOCS_DIR.mkdir(parents=True,exist_ok=True)
        saved=[]
        for item in evidence_uploads:
            safe_name=Path(item.name).name.replace("\x00","")[:180]
            if not safe_name or safe_name in {".",".."}:
                continue
            destination=DOCS_DIR/safe_name
            if destination.exists():
                destination=DOCS_DIR/(destination.stem+"_"+uuid.uuid4().hex[:8]+destination.suffix)
            destination.write_bytes(item.getvalue())
            saved.append(destination.name)
        st.success(f"Saved {len(saved)} file(s): {', '.join(saved)}")
    st.write("You can also place vetted files directly in `data/documents`.")
    if st.button("Run document ingestion",type="primary"):
        with st.spinner("Extracting and indexing documents…"):
            try:
                outcome=ingest_folder()
                st.json(outcome)
            except Exception as exc: st.error(f"Ingestion failed: {type(exc).__name__}: {exc}")
    st.caption("Do not index untrusted documents as production knowledge. Quarantined files are stored in data/quarantine for manual review.")

with soc_tab:
    st.subheader("📊 Security Operations Center & Digital Forensics")
    event_filter=st.text_input("🔍 Filter forensic events by query text, session, status, or canary reference", placeholder="Search across all forensic logs...")
    audit_all=fetch_logs(10000)
    hp_all=fetch_honeypot_activity(10000)
    tokens_all=list_tokens(10000)
    lifecycle_all=list_canary_events(limit=1000)
    
    m1,m2,m3,m4=st.columns(4)
    m1.metric("AI Audit Events", count_audit_events())
    m2.metric("Attacks Contained", sum(1 for x in audit_all if x.get("status")!="SAFE"))
    m3.metric("Canaries Issued", count_canaries())
    m4.metric("Honeypot Trap Triggers", count_canary_uses())
    
    st.write("")
    
    subtab1, subtab2, subtab3, subtab4 = st.tabs([
        "🛡️ AI Detection & Interception Events",
        "🍯 Honeypot Trap Activity",
        "🏷️ Issued Canary Tokens",
        "🔄 Canary Lifecycle Timeline"
    ])
    
    with subtab1:
        st.markdown("**Real-time AI query classification, prompt injection detection, and canary dispatch records.**")
        rows=[r for r in audit_all if not event_filter or event_filter.lower() in json.dumps(r,default=str).lower()]
        if rows:
            df_audit=pd.DataFrame(rows)
            preferred_order=["timestamp","query","status","routing_reason","confidence_score","syntax_score","semantic_score","canary_token","detector_mode","client_ip","session_id"]
            cols=[c for c in preferred_order if c in df_audit.columns] + [c for c in df_audit.columns if c not in preferred_order]
            df_audit=df_audit[cols]
            st.dataframe(df_audit,use_container_width=True,hide_index=True)
            st.download_button("📥 Download Audit CSV",data=df_audit.to_csv(index=False),file_name="honeyrag_audit.csv",mime="text/csv")
        else:
            st.info("No AI audit events match the filter.")
            
    with subtab2:
        st.markdown("**Unauthorized interactions recorded by the local honeypot trap portal (`/login`).**")
        activity=[r for r in hp_all if not event_filter or event_filter.lower() in json.dumps(r,default=str).lower()]
        if activity:
            df_hp=pd.DataFrame(activity)
            preferred_hp=["timestamp","attacker_ip","service","action","credential_fingerprint","session_id"]
            cols=[c for c in preferred_hp if c in df_hp.columns] + [c for c in df_hp.columns if c not in preferred_hp]
            df_hp=df_hp[cols]
            st.dataframe(df_hp,use_container_width=True,hide_index=True)
            st.download_button("📥 Download Honeypot CSV",data=df_hp.to_csv(index=False),file_name="honeyrag_honeypot.csv",mime="text/csv")
        else:
            st.info("No honeypot interactions match the filter.")
            
    with subtab3:
        st.markdown("**Cryptographic synthetic canaries generated for deception routing.**")
        tokens=[r for r in tokens_all if not event_filter or event_filter.lower() in json.dumps(r,default=str).lower()]
        if tokens:
            df_tokens=pd.DataFrame(tokens)
            st.dataframe(df_tokens,use_container_width=True,hide_index=True)
            st.download_button("📥 Download Canaries CSV",data=df_tokens.to_csv(index=False),file_name="honeyrag_canaries.csv",mime="text/csv")
        else:
            st.info("No canary tokens match the filter.")
            
    with subtab4:
        st.markdown("**Complete token lifecycle history: `ISSUED` ➔ `PRESENTED` ➔ `SUBMITTED` ➔ `VERIFIED`.**")
        lifecycle=[r for r in lifecycle_all if not event_filter or event_filter.lower() in json.dumps(r,default=str).lower()]
        if lifecycle:
            df_life=pd.DataFrame(lifecycle)
            st.dataframe(df_life,use_container_width=True,hide_index=True)
            st.download_button("📥 Download Lifecycle History CSV",data=df_life.to_csv(index=False),file_name="honeyrag_canary_events.csv",mime="text/csv")
        else:
            st.info("No lifecycle events match the filter.")
            
    st.write("")
    if st.button("🔄 Refresh SOC Data"): st.rerun()

with system_tab:
    st.subheader("Runtime configuration")
    st.json({"OS target":"Windows 10 22H2 / Windows 11 x64","runtime":"Native Python; no Docker/WSL",
             "detection_model":DETECTION_MODEL,"detector_device":"CPU","embedding_model":EMBEDDING_MODEL,
             "embedding_dimensions":EMBEDDING_DIM,"Qdrant":"embedded persistent local mode","HNSW M":QDRANT_HNSW_M,"ef_search":QDRANT_EF_SEARCH,
             "threshold":DETECTION_THRESHOLD,"syntax_weight":SYNTAX_WEIGHT,"semantic_weight":SEMANTIC_WEIGHT,
             "Ollama API":OLLAMA_URL,"LLM model":OLLAMA_MODEL})
    try: st.json(collection_info())
    except Exception as exc: st.warning(f"Vector store not initialized yet: {exc}")
    st.markdown("**Hardware profile:** 16 GB system RAM recommended; 4 GB NVIDIA VRAM is treated as constrained. DeBERTa and embeddings run on CPU, while Ollama may use GPU layers when available.")
    st.markdown("**Security boundary:** this demonstration binds services to localhost. It is not an Internet-facing production service.")
