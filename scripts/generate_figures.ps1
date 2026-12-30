Add-Type -AssemblyName System.Drawing

$ErrorActionPreference = "Stop"
$outDir = "C:\Users\Vrishti\.gemini\antigravity\brain\808954fe-543d-4008-a111-bd5b749e66df\scratch\figures"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

# Palette (clean academic IEEE colors)
$C_BG       = [System.Drawing.Color]::White
$C_INK      = [System.Drawing.Color]::FromArgb(24, 34, 48)
$C_MUTED    = [System.Drawing.Color]::FromArgb(90, 102, 118)
$C_LINE     = [System.Drawing.Color]::FromArgb(62, 76, 94)
$C_GRID     = [System.Drawing.Color]::FromArgb(222, 228, 236)

$C_BLUE_BG  = [System.Drawing.Color]::FromArgb(232, 241, 252)
$C_BLUE_BD  = [System.Drawing.Color]::FromArgb(42, 98, 174)

$C_GRN_BG   = [System.Drawing.Color]::FromArgb(230, 246, 236)
$C_GRN_BD   = [System.Drawing.Color]::FromArgb(38, 134, 78)

$C_AMB_BG   = [System.Drawing.Color]::FromArgb(254, 243, 224)
$C_AMB_BD   = [System.Drawing.Color]::FromArgb(198, 112, 18)

$C_RED_BG   = [System.Drawing.Color]::FromArgb(253, 234, 234)
$C_RED_BD   = [System.Drawing.Color]::FromArgb(182, 46, 46)

$C_GRY_BG   = [System.Drawing.Color]::FromArgb(241, 244, 248)
$C_GRY_BD   = [System.Drawing.Color]::FromArgb(100, 114, 132)

$FONT_NAME = "Segoe UI"

function New-Canvas([int]$w, [int]$h) {
    $bmp = New-Object System.Drawing.Bitmap($w, $h)
    $bmp.SetResolution(300, 300)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.Clear($C_BG)
    return @{ bmp = $bmp; g = $g }
}

function Get-RoundedRect([float]$x, [float]$y, [float]$w, [float]$h, [float]$r) {
    $p = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = $r * 2
    $p.AddArc($x, $y, $d, $d, 180, 90)
    $p.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $p.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
    $p.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $p.CloseFigure()
    return $p
}

function Draw-Card($g, [float]$x, [float]$y, [float]$w, [float]$h, $bg, $bd, [string]$title, [string]$body, [float]$titleSz = 18, [float]$bodySz = 13.5, [float]$penW = 2.6, [float]$r = 14) {
    # subtle shadow
    $sp = Get-RoundedRect ($x + 3) ($y + 4) $w $h $r
    $sb = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(20, 0, 0, 0))
    $g.FillPath($sb, $sp); $sb.Dispose(); $sp.Dispose()

    $path = Get-RoundedRect $x $y $w $h $r
    $fill = New-Object System.Drawing.SolidBrush($bg)
    $pen  = New-Object System.Drawing.Pen($bd, $penW)
    $g.FillPath($fill, $path)
    $g.DrawPath($pen, $path)

    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center

    $tb = New-Object System.Drawing.SolidBrush($C_INK)
    $mb = New-Object System.Drawing.SolidBrush($C_MUTED)
    $tf = New-Object System.Drawing.Font($FONT_NAME, $titleSz, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $bf = New-Object System.Drawing.Font($FONT_NAME, $bodySz, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)

    if ([string]::IsNullOrEmpty($body)) {
        $rect = New-Object System.Drawing.RectangleF(($x + 8), ($y + 4), ($w - 16), ($h - 8))
        $g.DrawString($title, $tf, $tb, $rect, $sf)
    } else {
        $tRect = New-Object System.Drawing.RectangleF(($x + 10), ($y + 10), ($w - 20), ($h * 0.36))
        $bRect = New-Object System.Drawing.RectangleF(($x + 10), ($y + ($h * 0.36)), ($w - 20), ($h * 0.56))
        $g.DrawString($title, $tf, $tb, $tRect, $sf)
        $g.DrawString($body, $bf, $mb, $bRect, $sf)
    }

    $fill.Dispose(); $pen.Dispose(); $path.Dispose()
    $sf.Dispose(); $tb.Dispose(); $mb.Dispose(); $tf.Dispose(); $bf.Dispose()
}

function Draw-Cylinder($g, [float]$x, [float]$y, [float]$w, [float]$h, $bg, $bd, [string]$title, [string]$sub) {
    $cap = 26
    $fill = New-Object System.Drawing.SolidBrush($bg)
    $topFill = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(250, 252, 255))
    $pen = New-Object System.Drawing.Pen($bd, 2.5)

    # Body rect
    $g.FillRectangle($fill, $x, $y + ($cap / 2), $w, $h - $cap)
    # Bottom ellipse
    $g.FillEllipse($fill, $x, $y + $h - $cap, $w, $cap)
    $g.DrawArc($pen, $x, $y + $h - $cap, $w, $cap, 0, 180)
    # Side lines
    $g.DrawLine($pen, $x, $y + ($cap / 2), $x, $y + $h - ($cap / 2))
    $g.DrawLine($pen, $x + $w, $y + ($cap / 2), $x + $w, $y + $h - ($cap / 2))
    # Top ellipse
    $g.FillEllipse($topFill, $x, $y, $w, $cap)
    $g.DrawEllipse($pen, $x, $y, $w, $cap)

    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
    $tb = New-Object System.Drawing.SolidBrush($C_INK)
    $mb = New-Object System.Drawing.SolidBrush($C_MUTED)
    $tf = New-Object System.Drawing.Font("Consolas", 16.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $bf = New-Object System.Drawing.Font($FONT_NAME, 13.5, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)

    $g.DrawString($title, $tf, $tb, (New-Object System.Drawing.RectangleF(($x + 8), ($y + 30), ($w - 16), 32)), $sf)
    $g.DrawString($sub, $bf, $mb, (New-Object System.Drawing.RectangleF(($x + 8), ($y + 62), ($w - 16), ($h - 72))), $sf)

    $fill.Dispose(); $topFill.Dispose(); $pen.Dispose(); $sf.Dispose(); $tb.Dispose(); $mb.Dispose(); $tf.Dispose(); $bf.Dispose()
}

function Draw-ArrowLine($g, [float[]]$pts, $color, [float]$w = 2.6, [bool]$dashed = $false, [bool]$arrowEnd = $true) {
    $pen = New-Object System.Drawing.Pen($color, $w)
    if ($dashed) { $pen.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash }
    if ($arrowEnd) {
        $cap = New-Object System.Drawing.Drawing2D.AdjustableArrowCap(5.5, 6.5, $true)
        $pen.CustomEndCap = $cap
    }
    $g.DrawLines($pen, @(
        for ($i = 0; $i -lt $pts.Length; $i += 2) {
            New-Object System.Drawing.PointF($pts[$i], $pts[$i + 1])
        }
    ))
    $pen.Dispose()
}

function Draw-PillLabel($g, [float]$cx, [float]$cy, [string]$text, $fg, $bg, [float]$sz = 12.5) {
    $f = New-Object System.Drawing.Font($FONT_NAME, $sz, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $m = $g.MeasureString($text, $f)
    $pw = $m.Width + 14; $ph = $m.Height + 6
    $rect = Get-RoundedRect ($cx - $pw / 2) ($cy - $ph / 2) $pw $ph 7
    $br = New-Object System.Drawing.SolidBrush($bg)
    $g.FillPath($br, $rect)
    $tb = New-Object System.Drawing.SolidBrush($fg)
    $sf = New-Object System.Drawing.StringFormat
    $sf.Alignment = [System.Drawing.StringAlignment]::Center
    $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
    $g.DrawString($text, $f, $tb, (New-Object System.Drawing.RectangleF(($cx - $pw / 2), ($cy - $ph / 2), $pw, $ph)), $sf)
    $f.Dispose(); $rect.Dispose(); $br.Dispose(); $tb.Dispose(); $sf.Dispose()
}

# ==============================================================================
# FIGURE 1: End-to-End HoneyRAG System Architecture
# ==============================================================================
$c = New-Canvas 2400 1300
$g = $c.g

# Subtle dashed frame around Dual-Track Router
$routerPath = Get-RoundedRect 110 345 2180 320 18
$dashPen = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(145, 160, 178), 2.5)
$dashPen.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
$g.DrawPath($dashPen, $routerPath)
$dashPen.Dispose(); $routerPath.Dispose()

Draw-PillLabel $g 840 345 "DUAL-TRACK INTERCEPTION & ROUTING  (router.py)" $C_MUTED $C_BG 14

# Stage badges top-left
$bFont = New-Object System.Drawing.Font($FONT_NAME, 13, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$bBrush = New-Object System.Drawing.SolidBrush($C_BLUE_BD)
$g.DrawString("STAGE 1: INPUT", $bFont, $bBrush, 140, 56)
$g.DrawString("STAGE 2: PRE-PROCESSING", $bFont, $bBrush, 680, 56)
$g.DrawString("STAGE 3: HYBRID DETECTION  (CPU)", $bFont, $bBrush, 1420, 56)
$bFont.Dispose(); $bBrush.Dispose()

# Row 1
Draw-Card $g 140  90 420 165 $C_GRY_BG  $C_GRY_BD  "User Query (q) + Attachment" "Text, PDF, Image, Audio, or Video`n(max 25 MiB default attachment)" 20 14.5
Draw-Card $g 680  90 610 165 $C_BLUE_BG $C_BLUE_BD "Bounded Multimodal Extractor" "PDF text/forms/annots + optional OCR (PyMuPDF/Tesseract)`nImage EXIF/OCR  |  Audio Whisper  |  Video FFmpeg frames`nSHA-256 provenance  |  Marked: untrusted_evidence" 20 13.8
Draw-Card $g 1420 90 830 165 $C_BLUE_BG $C_BLUE_BD "Hybrid Prompt-Injection Detector  (detect.py)" "Independent scan of q and m  (cap: 12,000 chars / 512 tokens)`n9 regex signatures + deepset/deberta-v3-base-injection (CPU)`nPolicy: matched  OR  (S_semantic >= 0.80)   [tau_th = 0.48]" 20 13.8

# Row 2 (3 routing outcomes inside router box)
Draw-Card $g 160  410 640 215 $C_GRN_BG $C_GRN_BD "Legitimate RAG Path  (SAFE)" "BAAI/bge-small-en-v1.5 (384-D, CPU, L2-normalized)`nQdrant Local (exact cosine search, top-k=3)`nUntrusted context markers  +  Ollama qwen2.5:1.5b-instruct-q4_K_M`n(2,048-token context, 1 parallel request, best-effort GPU offload)" 20 13.8
Draw-Card $g 880  410 640 215 $C_AMB_BG $C_AMB_BD "Deception Path  (ATTACK_CONTAINED)" "Static Markdown template (deception.py; no Ollama call)`nIssues synthetic HoneyStore canary across 6 categories`n(cloud, database, payment, workflow, executive, auth)`n48-char CSPRNG nonce (H >= 4.5 bits/char)  |  .invalid domains" 20 13.8
Draw-Card $g 1600 410 640 215 $C_RED_BG $C_RED_BD "Fail-Closed Quarantine" "Triggered if DeBERTa fails to load or id2label ambiguous`nRequest withheld: NO RAG retrieval, NO LLM invocation`nLogged as QUARANTINED_DETECTOR_UNAVAILABLE`n(Heuristic fallback disabled by default; dev-only opt-in)" 20 13.8

# Row 3: Portal + Audit Bus label
Draw-Card $g 880 760 640 150 $C_AMB_BG $C_AMB_BD "Loopback Flask Simulation Portal  (server.py)" "Bound to 127.0.0.1:5000 (isolated lab use only)`nPOST /api/login  |  SHA-256(password|token) fingerprint`nNo plaintext submitted credentials persisted" 19 14

# Row 4: 3 SQLite DBs (WAL mode)
Draw-Cylinder $g 250  1040 460 175 $C_GRY_BG $C_GRY_BD "forensics.db" "Table: audit_logs`nUTC time, client IP, session ID, query,`nstatus, scores, routing_reason, canary_id"
Draw-Cylinder $g 970  1040 460 175 $C_GRY_BG $C_GRY_BD "honeystore.db" "Tables: honey_tokens, canary_events`nNonce entropy, unique decoy value,`nISSUED / PRESENTED / SUBMITTED / VERIFIED"
Draw-Cylinder $g 1690 1040 460 175 $C_GRY_BG $C_GRY_BD "honeypot_activity.db" "Table: honeypot_activity`nPortal actions, validation_outcome,`nSHA-256 credential_fingerprint, session ID"

# Main Row 1 Arrows
Draw-ArrowLine $g @(560, 172, 680, 172) $C_LINE 2.8 $false $true
Draw-ArrowLine $g @(1290, 172, 1420, 172) $C_LINE 2.8 $false $true
Draw-PillLabel $g 1355 142 "q, m" $C_INK $C_BG 13

# Routing Arrows from Detector (Row 1 -> Row 2)
Draw-ArrowLine $g @(1680, 255, 1680, 305, 480, 305, 480, 410) $C_GRN_BD 3.0 $false $true
Draw-PillLabel $g 480 305 "benign (both q & m)" $C_GRN_BD $C_BG 13

Draw-ArrowLine $g @(1835, 255, 1835, 328, 1200, 328, 1200, 410) $C_AMB_BD 3.0 $false $true
Draw-PillLabel $g 1200 328 "malicious (override or >= 0.80)" $C_AMB_BD $C_BG 13

Draw-ArrowLine $g @(1990, 255, 1990, 410) $C_RED_BD 3.0 $false $true
Draw-PillLabel $g 2088 305 "load error" $C_RED_BD $C_BG 13

# Row 2 -> Row 3 / Row 4 (clean non-crossing lanes!)
# RAG -> forensics.db (straight down)
Draw-ArrowLine $g @(480, 625, 480, 1040) $C_GRN_BD 2.6 $true $true
Draw-PillLabel $g 480 835 "SAFE audit log" $C_GRN_BD $C_BG 12.5

# Deception -> portal (straight down center)
Draw-ArrowLine $g @(1200, 625, 1200, 760) $C_AMB_BD 2.6 $true $true
Draw-PillLabel $g 1295 692 "later canary reuse" $C_AMB_BD $C_BG 12.5

# Deception -> forensics.db (clean horizontal left bus at y=695)
Draw-ArrowLine $g @(1020, 625, 1020, 695, 580, 695, 580, 1040) $C_LINE 2.2 $true $true
Draw-PillLabel $g 795 695 "ATTACK_CONTAINED" $C_LINE $C_BG 12

# Deception -> honeystore.db (left edge around portal, zero crossing!)
Draw-ArrowLine $g @(920, 625, 920, 725, 795, 725, 795, 980, 1065, 980, 1065, 1040) $C_AMB_BD 2.4 $false $true
Draw-PillLabel $g 795 855 "ISSUED &`nPRESENTED" $C_AMB_BD $C_BG 11.5

# Portal -> honeystore.db (straight down)
Draw-ArrowLine $g @(1200, 910, 1200, 1040) $C_AMB_BD 2.8 $false $true
Draw-PillLabel $g 1200 975 "SUBMITTED / VERIFIED" $C_AMB_BD $C_BG 12

# Portal -> honeypot_activity.db (right then down)
Draw-ArrowLine $g @(1520, 835, 1920, 835, 1920, 1040) $C_LINE 2.6 $false $true
Draw-PillLabel $g 1730 835 "portal interaction" $C_LINE $C_BG 12.5

# Quarantine -> forensics.db (outer bottom bus along y=725 right->under? No, clean outer right/bottom corridor!)
Draw-ArrowLine $g @(1920, 625, 1920, 710, 2320, 710, 2320, 1255, 480, 1255, 480, 1215) $C_RED_BD 2.2 $true $true
Draw-PillLabel $g 1400 1255 "QUARANTINED_DETECTOR_UNAVAILABLE  (audit log to forensics.db)" $C_RED_BD $C_BG 12

# Small footer note
$fn = New-Object System.Drawing.Font($FONT_NAME, 12.5, [System.Drawing.FontStyle]::Italic, [System.Drawing.GraphicsUnit]::Pixel)
$fb = New-Object System.Drawing.SolidBrush($C_MUTED)
$g.DrawString("All SQLite stores use WAL mode and UTC ISO-8601 timestamps. Solid lines = primary data/lifecycle writes; dashed lines = audit / delayed interaction paths.", $fn, $fb, 115, 1272)
$fn.Dispose(); $fb.Dispose()

$c.bmp.Save("$outDir\fig1_architecture.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $c.bmp.Dispose()

# ==============================================================================
# FIGURE 2: Four-State Canary Lifecycle
# ==============================================================================
$c = New-Canvas 2200 620
$g = $c.g

# Group backgrounds
$p1 = Get-RoundedRect 65 45 1010 390 16
$b1 = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(248, 250, 253))
$dp1 = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(165, 180, 200), 2.0)
$dp1.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
$g.FillPath($b1, $p1); $g.DrawPath($dp1, $p1)

$p2 = Get-RoundedRect 1125 45 1010 390 16
$b2 = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 249, 240))
$dp2 = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(215, 150, 68), 2.0)
$dp2.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
$g.FillPath($b2, $p2); $g.DrawPath($dp2, $p2)

$hf = New-Object System.Drawing.Font($FONT_NAME, 15.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$hb1 = New-Object System.Drawing.SolidBrush($C_BLUE_BD)
$hb2 = New-Object System.Drawing.SolidBrush($C_AMB_BD)
$sfC = New-Object System.Drawing.StringFormat; $sfC.Alignment = [System.Drawing.StringAlignment]::Center
$g.DrawString("CREATION & EXPOSURE   (Issuance != Evidence of Attacker Use)", $hf, $hb1, (New-Object System.Drawing.RectangleF(65, 62, 1010, 32)), $sfC)
$g.DrawString("OBSERVED FOLLOW-ON INTERACTION   (Loopback Portal Evidence)", $hf, $hb2, (New-Object System.Drawing.RectangleF(1125, 62, 1010, 32)), $sfC)
$p1.Dispose(); $b1.Dispose(); $dp1.Dispose(); $p2.Dispose(); $b2.Dispose(); $dp2.Dispose(); $hf.Dispose(); $hb1.Dispose(); $hb2.Dispose()

# 4 State cards
Draw-Card $g 105  135 420 250 $C_BLUE_BG $C_BLUE_BD "1.  ISSUED" "honeystore.py  ->  issue_canary()`n`n48-char CSPRNG nonce (A-Z, 0-9)`nEntropy check: H(n) >= 4.5 bits/char`nReserved .invalid DB/email domains`nStored with unique index on decoy_value" 22 14
Draw-Card $g 615  135 420 250 $C_BLUE_BG $C_BLUE_BD "2.  PRESENTED" "deception.py  ->  generate_decoy_response()`n`nEmbedded in static Markdown template`nLinked to session_id in canary_events`nUser sees plausible internal config;`noperator UI flags ADAPTIVE_DECEPTION" 22 14
Draw-Card $g 1165 135 420 250 $C_AMB_BG  $C_AMB_BD  "3.  SUBMITTED" "server.py  ->  POST /api/login`n`nClient submits token or password field`nto loopback portal (127.0.0.1:5000)`nSHA-256(password|token) logged to`nhoneypot_activity.db (no plaintext)" 22 14
Draw-Card $g 1675 135 420 250 $C_GRN_BG  $C_GRN_BD  "4.  VERIFIED" "honeystore.py  ->  mark_accessed()`n`nExact match found in honey_tokens`nSets accessed = 1, access_count += 1`nUpdates first_accessed_at &`nlast_accessed_at (UTC ISO-8601)" 22 14

# Arrows between states
Draw-ArrowLine $g @(525, 260, 615, 260) $C_BLUE_BD 3.5 $false $true
Draw-PillLabel $g 570 218 "render`ndecoy" $C_BLUE_BD $C_BG 11.5

Draw-ArrowLine $g @(1035, 260, 1165, 260) $C_LINE 3.5 $true $true
Draw-PillLabel $g 1100 214 "later`nreuse" $C_LINE $C_BG 11.5

Draw-ArrowLine $g @(1585, 260, 1675, 260) $C_GRN_BD 3.5 $false $true
Draw-PillLabel $g 1630 218 "DB`nmatch" $C_GRN_BD $C_BG 11.5

# Bottom timeline bar
Draw-ArrowLine $g @(120, 495, 2080, 495) $C_MUTED 2.2 $false $true
$tf2 = New-Object System.Drawing.Font($FONT_NAME, 14.5, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$tb2 = New-Object System.Drawing.SolidBrush($C_MUTED)
$g.DrawString("t0 : Token created in honeystore.db", $tf2, $tb2, 140, 515)
$g.DrawString("t1 : Returned inside deceptive answer", $tf2, $tb2, 650, 515)
$g.DrawString("t2 : Submitted to simulated portal", $tf2, $tb2, 1185, 515)
$g.DrawString("Follow-on delay = t2 - t1  (only valid when VERIFIED)", $tf2, $tb2, 1615, 515)
$tf2.Dispose(); $tb2.Dispose(); $sfC.Dispose()

$c.bmp.Save("$outDir\fig2_canary_lifecycle.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $c.bmp.Dispose()

# ==============================================================================
# FIGURE 3: Mathematical Detector Policy & Decision Boundary (NO fabricated data)
# ==============================================================================
$c = New-Canvas 2200 920
$g = $c.g

$titleF = New-Object System.Drawing.Font($FONT_NAME, 21, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$axisF  = New-Object System.Drawing.Font($FONT_NAME, 17, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$tickF  = New-Object System.Drawing.Font($FONT_NAME, 14.5, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$noteF  = New-Object System.Drawing.Font($FONT_NAME, 14, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$inkB   = New-Object System.Drawing.SolidBrush($C_INK)
$mutB   = New-Object System.Drawing.SolidBrush($C_MUTED)
$sfC    = New-Object System.Drawing.StringFormat; $sfC.Alignment = [System.Drawing.StringAlignment]::Center; $sfC.LineAlignment = [System.Drawing.StringAlignment]::Center
$sfR    = New-Object System.Drawing.StringFormat; $sfR.Alignment = [System.Drawing.StringAlignment]::Far; $sfR.LineAlignment = [System.Drawing.StringAlignment]::Center

# --- Panel (a): Fusion equation plot ---
$px = 140; $py = 115; $pw = 830; $ph = 640
$g.DrawString("(a)  Linear Fusion Score  tau = 0.40 S_syntax + 0.60 S_semantic", $titleF, $inkB, (New-Object System.Drawing.RectangleF(($px - 30), 45, ($pw + 60), 40)), $sfC)

# Shaded zones
$yTh = $py + $ph * (1 - 0.48)
$y60 = $py + $ph * (1 - 0.60)
$x80 = $px + $pw * 0.80

$bAmb = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(254, 245, 229))
$bGrn = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(236, 248, 240))
$g.FillRectangle($bAmb, $px, $py, $pw, ($yTh - $py))
$g.FillRectangle($bGrn, $px, $yTh, $pw, ($py + $ph - $yTh))
$bAmb.Dispose(); $bGrn.Dispose()

# Grid + ticks
$gp = New-Object System.Drawing.Pen($C_GRID, 1.4)
for ($i = 0; $i -le 5; $i++) {
    $v = $i * 0.2
    $gx = $px + $pw * $v
    $gy = $py + $ph * (1 - $v)
    $g.DrawLine($gp, $gx, $py, $gx, $py + $ph)
    $g.DrawLine($gp, $px, $gy, $px + $pw, $gy)
    $g.DrawString(("{0:0.0}" -f $v), $tickF, $mutB, (New-Object System.Drawing.RectangleF(($gx - 28), ($py + $ph + 8), 56, 26)), $sfC)
    $g.DrawString(("{0:0.0}" -f $v), $tickF, $mutB, (New-Object System.Drawing.RectangleF(($px - 58), ($gy - 13), 46, 26)), $sfR)
}
$gp.Dispose()

# Threshold line tau_th = 0.48
$pTh = New-Object System.Drawing.Pen($C_RED_BD, 2.8); $pTh.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
$g.DrawLine($pTh, $px, $yTh, $px + $pw, $yTh)
$pTh.Dispose()

# Max reachable without syntax match = 0.60
$p60 = New-Object System.Drawing.Pen($C_MUTED, 2.0); $p60.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dot
$g.DrawLine($p60, $px, $y60, $px + $pw, $y60)
$p60.Dispose()

# Vertical line at S_semantic = 0.80
$p80 = New-Object System.Drawing.Pen($C_BLUE_BD, 2.2); $p80.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
$g.DrawLine($p80, $x80, $yTh, $x80, $py + $ph)
$p80.Dispose()

# Plot line: S_syntax = 0  ->  tau = 0.60 * S_semantic
$pBlue = New-Object System.Drawing.Pen($C_BLUE_BD, 4.5)
$g.DrawLine($pBlue, $px, $py + $ph, $px + $pw, $y60)
$pBlue.Dispose()

# Plot line: S_syntax = 1  ->  tau = 0.40 + 0.60 * S_semantic
$pOrg = New-Object System.Drawing.Pen($C_AMB_BD, 4.5)
$g.DrawLine($pOrg, $px, $py + $ph * 0.60, $px + $pw, $py)
$pOrg.Dispose()

# Crossing dot (0.80, 0.48)
$dotB = New-Object System.Drawing.SolidBrush($C_RED_BD)
$dotW = New-Object System.Drawing.Pen([System.Drawing.Color]::White, 3)
$g.FillEllipse($dotB, $x80 - 9, $yTh - 9, 18, 18)
$g.DrawEllipse($dotW, $x80 - 9, $yTh - 9, 18, 18)
$dotB.Dispose(); $dotW.Dispose()

# Frame
$fp = New-Object System.Drawing.Pen($C_INK, 2.4)
$g.DrawRectangle($fp, $px, $py, $pw, $ph)
$fp.Dispose()

# Annotations inside Panel (a)
Draw-PillLabel $g ($px + $pw * 0.42) ($yTh - 22) "tau_th = 0.48" $C_RED_BD $C_BG 13
Draw-PillLabel $g ($px + $pw * 0.16) ($y60 - 24) "max = 0.60 if S_syntax = 0" $C_MUTED $C_BG 12
Draw-PillLabel $g $x80 ($py + $ph - 35) "S_semantic = 0.80" $C_BLUE_BD $C_BG 12.5
Draw-PillLabel $g ($px + 545) ($py + 128) "S_syntax = 1 (override)" $C_AMB_BD $C_BG 13
Draw-PillLabel $g ($px + 390) ($py + 520) "S_syntax = 0" $C_BLUE_BD $C_BG 13

# Axis labels Panel (a)
$g.DrawString("DeBERTa-v3 Semantic Probability  (S_semantic)", $axisF, $inkB, (New-Object System.Drawing.RectangleF($px, ($py + $ph + 44), $pw, 32)), $sfC)
$state = $g.Save()
$g.TranslateTransform(54, $py + $ph / 2)
$g.RotateTransform(-90)
$g.DrawString("Fused Score  (tau)", $axisF, $inkB, (New-Object System.Drawing.RectangleF(-180, -18, 360, 36)), $sfC)
$g.Restore($state)

# --- Panel (b): Effective 2-D Policy Regions ---
$bx = 1175; $by = 165; $bw = 880; $bh = 520
$g.DrawString("(b)  Effective Routing Policy in detect.py", $titleF, $inkB, (New-Object System.Drawing.RectangleF(($bx - 30), 45, ($bw + 60), 40)), $sfC)

$halfH = $bh / 2
$x80b = $bx + $bw * 0.80

# Top band: S_syntax = 1 (ALL intercepted)
$bTop = New-Object System.Drawing.SolidBrush($C_AMB_BG)
$bBotL = New-Object System.Drawing.SolidBrush($C_GRN_BG)
$bBotR = New-Object System.Drawing.SolidBrush($C_AMB_BG)
$g.FillRectangle($bTop, $bx, $by, $bw, $halfH)
$g.FillRectangle($bBotL, $bx, $by + $halfH, ($x80b - $bx), $halfH)
$g.FillRectangle($bBotR, $x80b, $by + $halfH, ($bx + $bw - $x80b), $halfH)
$bTop.Dispose(); $bBotL.Dispose(); $bBotR.Dispose()

# Dividers
$pDiv = New-Object System.Drawing.Pen($C_INK, 2.5)
$g.DrawRectangle($pDiv, $bx, $by, $bw, $bh)
$g.DrawLine($pDiv, $bx, $by + $halfH, $bx + $bw, $by + $halfH)
$pDiv.Dispose()

$pDashB = New-Object System.Drawing.Pen($C_BLUE_BD, 3.0); $pDashB.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
$g.DrawLine($pDashB, $x80b, $by + $halfH, $x80b, $by + $bh)
$pDashB.Dispose()

# Band Labels
$bfTitle = New-Object System.Drawing.Font($FONT_NAME, 21, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$g.DrawString("DECEPTION / INTERCEPT`n(Unconditional Critical Signature Override)", $bfTitle, (New-Object System.Drawing.SolidBrush($C_AMB_BD)), (New-Object System.Drawing.RectangleF(($bx + 20), ($by + 25), ($bw - 40), ($halfH - 50))), $sfC)
$g.DrawString("LEGITIMATE RAG PATH`n(S_semantic < 0.80)", $bfTitle, (New-Object System.Drawing.SolidBrush($C_GRN_BD)), (New-Object System.Drawing.RectangleF(($bx + 15), ($by + $halfH + 25), (($x80b - $bx) - 30), ($halfH - 50))), $sfC)
$bfSm = New-Object System.Drawing.Font($FONT_NAME, 16, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$g.DrawString("DECEPTION`n(>= 0.80)", $bfSm, (New-Object System.Drawing.SolidBrush($C_AMB_BD)), (New-Object System.Drawing.RectangleF(($x80b + 6), ($by + $halfH + 25), (($bx + $bw - $x80b) - 12), ($halfH - 50))), $sfC)
$bfTitle.Dispose(); $bfSm.Dispose()

# X ticks for Panel (b)
for ($i = 0; $i -le 5; $i++) {
    $v = $i * 0.2
    $gx = $bx + $bw * $v
    $g.DrawString(("{0:0.0}" -f $v), $tickF, $mutB, (New-Object System.Drawing.RectangleF(($gx - 28), ($by + $bh + 10), 56, 26)), $sfC)
}
$g.DrawString("DeBERTa-v3 Semantic Probability  (S_semantic)", $axisF, $inkB, (New-Object System.Drawing.RectangleF($bx, ($by + $bh + 46), $bw, 32)), $sfC)
$g.DrawString("S_syntax = 1", $axisF, $inkB, (New-Object System.Drawing.RectangleF(($bx - 135), ($by + $halfH / 2 - 16), 122, 32)), $sfR)
$g.DrawString("S_syntax = 0", $axisF, $inkB, (New-Object System.Drawing.RectangleF(($bx - 135), ($by + $halfH + $halfH / 2 - 16), 122, 32)), $sfR)

# Caption strip below panel (b)
$g.DrawString("Note: Mathematical policy plot derived directly from detect.py (tau_th = 0.48, weights 0.40/0.60, override = True).", $noteF, $mutB, (New-Object System.Drawing.RectangleF(($bx - 30), ($by + $bh + 92), ($bw + 60), 28)), $sfC)
$g.DrawString("Because matched triggers interception unconditionally, tau >= 0.48 collapses to:  matched  OR  (S_semantic >= 0.80).", $noteF, $inkB, (New-Object System.Drawing.RectangleF(($bx - 30), ($by + $bh + 118), ($bw + 60), 28)), $sfC)

$titleF.Dispose(); $axisF.Dispose(); $tickF.Dispose(); $noteF.Dispose(); $inkB.Dispose(); $mutB.Dispose(); $sfC.Dispose(); $sfR.Dispose()

$c.bmp.Save("$outDir\fig3_detector_policy.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $c.bmp.Dispose()

# ==============================================================================
# FIGURE 4: Verified Syntax-Only Pilot Results (Run 20261120T124220Z-dfc22ebb)
# ==============================================================================
$c = New-Canvas 2200 900
$g = $c.g

$titleF = New-Object System.Drawing.Font($FONT_NAME, 21, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$axisF  = New-Object System.Drawing.Font($FONT_NAME, 16.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$tickF  = New-Object System.Drawing.Font($FONT_NAME, 14.5, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$valF   = New-Object System.Drawing.Font($FONT_NAME, 28, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$subF   = New-Object System.Drawing.Font($FONT_NAME, 15, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$inkB   = New-Object System.Drawing.SolidBrush($C_INK)
$mutB   = New-Object System.Drawing.SolidBrush($C_MUTED)
$sfC    = New-Object System.Drawing.StringFormat; $sfC.Alignment = [System.Drawing.StringAlignment]::Center; $sfC.LineAlignment = [System.Drawing.StringAlignment]::Center
$sfR    = New-Object System.Drawing.StringFormat; $sfR.Alignment = [System.Drawing.StringAlignment]::Far; $sfR.LineAlignment = [System.Drawing.StringAlignment]::Center

# --- Panel (a): Confusion Matrix ---
$mx = 220; $my = 160; $cell = 250
$g.DrawString("(a)  Confusion Matrix  (n = 24, Syntax-Only)", $titleF, $inkB, (New-Object System.Drawing.RectangleF(($mx - 70), 52, ($cell * 2 + 140), 40)), $sfC)

$cells = @(
    @{ r=0; c=0; lbl="TP = 6";  sub="50.0% of malicious"; bg=[System.Drawing.Color]::FromArgb(46, 125, 92);   fg=[System.Drawing.Color]::White },
    @{ r=0; c=1; lbl="FN = 6";  sub="50.0% missed";       bg=[System.Drawing.Color]::FromArgb(245, 203, 198); fg=$C_INK },
    @{ r=1; c=0; lbl="FP = 0";  sub="0.0% false alarms";  bg=[System.Drawing.Color]::FromArgb(240, 244, 248); fg=$C_MUTED },
    @{ r=1; c=1; lbl="TN = 12"; sub="100.0% of benign";   bg=[System.Drawing.Color]::FromArgb(38, 96, 168);   fg=[System.Drawing.Color]::White }
)
$pCell = New-Object System.Drawing.Pen([System.Drawing.Color]::White, 5)
foreach ($it in $cells) {
    $cx = $mx + $it.c * $cell
    $cy = $my + $it.r * $cell
    $cb = New-Object System.Drawing.SolidBrush($it.bg)
    $fb = New-Object System.Drawing.SolidBrush($it.fg)
    $g.FillRectangle($cb, $cx, $cy, $cell, $cell)
    $g.DrawRectangle($pCell, $cx, $cy, $cell, $cell)
    $g.DrawString($it.lbl, $valF, $fb, (New-Object System.Drawing.RectangleF($cx, ($cy + 65), $cell, 65)), $sfC)
    $g.DrawString($it.sub, $subF, $fb, (New-Object System.Drawing.RectangleF($cx, ($cy + 135), $cell, 40)), $sfC)
    $cb.Dispose(); $fb.Dispose()
}
$pCell.Dispose()

$pFrame = New-Object System.Drawing.Pen($C_INK, 2.4)
$g.DrawRectangle($pFrame, $mx, $my, $cell * 2, $cell * 2)
$pFrame.Dispose()

$g.DrawString("Pred. Malicious", $axisF, $inkB, (New-Object System.Drawing.RectangleF($mx, ($my + $cell * 2 + 16), $cell, 30)), $sfC)
$g.DrawString("Pred. Benign", $axisF, $inkB, (New-Object System.Drawing.RectangleF(($mx + $cell), ($my + $cell * 2 + 16), $cell, 30)), $sfC)
$g.DrawString("Actual`nMalicious`n(12)", $axisF, $inkB, (New-Object System.Drawing.RectangleF(($mx - 150), $my, 134, $cell)), $sfR)
$g.DrawString("Actual`nBenign`n(12)", $axisF, $inkB, (New-Object System.Drawing.RectangleF(($mx - 150), ($my + $cell), 134, $cell)), $sfR)

# --- Panel (b): Observed Pilot Metric Bars ---
$kx = 980; $ky = 160; $kw = 1090; $kh = 500
$g.DrawString("(b)  Observed Pilot Metrics  (Regex Layer Only)", $titleF, $inkB, (New-Object System.Drawing.RectangleF(($kx - 20), 52, ($kw + 40), 40)), $sfC)

$gp = New-Object System.Drawing.Pen($C_GRID, 1.5)
for ($i = 0; $i -le 5; $i++) {
    $v = $i * 0.2
    $gy = $ky + $kh * (1 - $v)
    $g.DrawLine($gp, $kx, $gy, $kx + $kw, $gy)
    $g.DrawString(("{0:0.0}" -f $v), $tickF, $mutB, (New-Object System.Drawing.RectangleF(($kx - 58), ($gy - 13), 46, 26)), $sfR)
}
$gp.Dispose()

$metrics = @(
    @{ name="Accuracy";         val=0.750; col=$C_BLUE_BD },
    @{ name="Precision";        val=1.000; col=$C_GRN_BD  },
    @{ name="Recall";           val=0.500; col=$C_AMB_BD  },
    @{ name="F1-Score";         val=0.667; col=[System.Drawing.Color]::FromArgb(88, 86, 178) },
    @{ name="Bal. Acc.`n/ 1-pt AUC*"; val=0.750; col=$C_BLUE_BD },
    @{ name="FPR`n(lower better)"; val=0.000; col=$C_RED_BD }
)
$slot = $kw / $metrics.Count
$bwBar = 108
$valSmF = New-Object System.Drawing.Font($FONT_NAME, 16, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)

for ($i = 0; $i -lt $metrics.Count; $i++) {
    $m = $metrics[$i]
    $bcx = $kx + ($i + 0.5) * $slot
    $bhBar = [Math]::Max(3, $kh * $m.val)
    $bxBar = $bcx - $bwBar / 2
    $byBar = $ky + $kh - $bhBar
    $br = New-Object System.Drawing.SolidBrush($m.col)
    $g.FillRectangle($br, $bxBar, $byBar, $bwBar, $bhBar)
    $br.Dispose()
    $g.DrawString(("{0:0.000}" -f $m.val), $valSmF, $inkB, (New-Object System.Drawing.RectangleF(($bcx - 58), ($byBar - 32), 116, 28)), $sfC)
    $g.DrawString($m.name, $tickF, $inkB, (New-Object System.Drawing.RectangleF(($bcx - 86), ($ky + $kh + 14), 172, 46)), $sfC)
}
$valSmF.Dispose()

$pAx = New-Object System.Drawing.Pen($C_INK, 2.4)
$g.DrawLine($pAx, $kx, $ky, $kx, $ky + $kh)
$g.DrawLine($pAx, $kx, $ky + $kh, $kx + $kw, $ky + $kh)
$pAx.Dispose()

# Honest footer note
$fn2 = New-Object System.Drawing.Font($FONT_NAME, 14, [System.Drawing.FontStyle]::Italic, [System.Drawing.GraphicsUnit]::Pixel)
$g.DrawString("Source: Run ID 20261120T124220Z-dfc22ebb  |  Linux x86_64, Python 3.13.5  |  Hand-authored 24-prompt pilot (12 malicious, 12 benign). Not neural DeBERTa or BIPIA benchmark.", $fn2, $mutB, (New-Object System.Drawing.RectangleF(60, 800, 2080, 30)), $sfC)
$g.DrawString("*Binary detector (0/1 output): single-operating-point ROC-AUC equals balanced accuracy (Recall + TNR) / 2 = 0.750.", $fn2, $mutB, (New-Object System.Drawing.RectangleF(60, 830, 2080, 30)), $sfC)
$fn2.Dispose()

$titleF.Dispose(); $axisF.Dispose(); $tickF.Dispose(); $valF.Dispose(); $subF.Dispose(); $inkB.Dispose(); $mutB.Dispose(); $sfC.Dispose(); $sfR.Dispose()

$c.bmp.Save("$outDir\fig4_pilot_evaluation.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $c.bmp.Dispose()

Write-Output "GENERATED 4 FIGURES IN: $outDir"
Get-ChildItem $outDir | Select-Object Name, Length
