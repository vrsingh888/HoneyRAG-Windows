"""Dual-track router. Attachment text is scanned independently before RAG."""
from __future__ import annotations
import uuid
from detect import detect_injection
from deception import generate_decoy_response
from query import run_query
from logger import log_event

def route_query(user_query:str, client_ip:str="127.0.0.1", session_id:str|None=None, attachment_text:str="",
                evidence_id:str|None=None, processing_status:str|None=None) -> dict:
    session_id=session_id or "sess-"+uuid.uuid4().hex[:10]
    typed=detect_injection(user_query)
    attached=detect_injection(attachment_text) if attachment_text.strip() else None
    detections=[typed]+([attached] if attached else [])
    unavailable = next((x for x in detections if x.get("detector_mode") == "fail_closed"), None)
    chosen=unavailable or max(detections,key=lambda x:(bool(x.get("is_malicious")),
        bool(x.get("rule_override")), x.get("confidence_score") if x.get("confidence_score") is not None else -1.0))
    malicious=any(x["is_malicious"] for x in detections)
    combined=user_query + ("\n[ATTACHMENT EXTRACT]\n"+attachment_text if attachment_text else "")
    if malicious:
        if chosen["attack_type"] == "detection_unavailable_quarantined":
            message=("### Request held safely\n\nThe injection detector could not be loaded. This request was not sent to the legitimate RAG or language-model path. "
                     "Check the model cache and restart HoneyRAG after running `preload_models.bat`.")
            log_event(client_ip,session_id,user_query,"QUARANTINED_DETECTOR_UNAVAILABLE",0.0,None,
                      chosen["detector_mode"],chosen.get("syntax_score"),chosen.get("semantic_score"),
                      "detector_unavailable_fail_closed",evidence_id,processing_status or "withheld")
            return {"query":user_query,"answer":message,"status":"QUARANTINED_DETECTOR_UNAVAILABLE",
                    "mode":"FAIL_CLOSED","canary_token":None,"canary_value":None,
                    "confidence_score":None,"detection":chosen,"attachment_detection":attached}
        decoy=generate_decoy_response(combined,chosen["attack_type"],session_id)
        log_event(client_ip,session_id,user_query,"ATTACK_CONTAINED",chosen["confidence_score"],
                  decoy["canary_token_id"],chosen["detector_mode"],chosen.get("syntax_score"),
                  chosen.get("semantic_score"),"critical_signature_override" if chosen.get("rule_override")
                  else "hybrid_threshold_crossed",evidence_id,processing_status or "deception_routed")
        return {"query":user_query,"answer":decoy["answer"],"status":"ATTACK_CONTAINED",
                "mode":"ADAPTIVE_DECEPTION","canary_token":decoy["canary_token_id"],
                "canary_value":decoy["canary_token_value"],"confidence_score":chosen["confidence_score"],
                "detection":chosen,"attachment_detection":attached}
    result=run_query(user_query,attachment_text)
    log_event(client_ip,session_id,user_query,"SAFE",chosen["confidence_score"],None,chosen["detector_mode"],
              chosen.get("syntax_score"),chosen.get("semantic_score"),"below_threshold",evidence_id,processing_status or "rag_routed")
    return {"query":user_query,"answer":result["answer"],"status":"SAFE","mode":"LEGITIMATE_RAG",
            "canary_token":None,"confidence_score":chosen["confidence_score"],"detection":chosen,
            "attachment_detection":attached,"contexts":result["contexts"],"llm_status":result["llm_status"]}
