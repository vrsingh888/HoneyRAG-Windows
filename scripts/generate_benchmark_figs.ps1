Add-Type -AssemblyName System.Drawing
$ErrorActionPreference = "Stop"

$resDir = "C:\Users\Vrishti\Downloads\Vrishti v2\HoneyRAG_Windows\evaluation\results\windows_journal_benchmark"
$outDir = "C:\Users\Vrishti\.gemini\antigravity\brain\808954fe-543d-4008-a111-bd5b749e66df\scratch\figures"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$roc = Get-Content "$resDir\roc_curves_data.json" -Raw | ConvertFrom-Json
$sum = Get-Content "$resDir\benchmark_summary.json" -Raw | ConvertFrom-Json

$C_BG      = [System.Drawing.Color]::White
$C_INK     = [System.Drawing.Color]::FromArgb(24, 34, 48)
$C_MUTED   = [System.Drawing.Color]::FromArgb(90, 102, 118)
$C_GRID    = [System.Drawing.Color]::FromArgb(224, 230, 238)
$C_BLUE    = [System.Drawing.Color]::FromArgb(38, 96, 168)
$C_GREEN   = [System.Drawing.Color]::FromArgb(36, 134, 78)
$C_AMBER   = [System.Drawing.Color]::FromArgb(204, 114, 18)
$C_RED     = [System.Drawing.Color]::FromArgb(186, 48, 48)
$C_PURPLE  = [System.Drawing.Color]::FromArgb(96, 82, 174)
$FONT_NAME = "Segoe UI"

function New-Canvas([int]$w, [int]$h) {
    $bmp = New-Object System.Drawing.Bitmap($w, $h)
    $bmp.SetResolution(300, 300)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.Clear($C_BG)
    return @{ bmp = $bmp; g = $g }
}

# ==============================================================================
# FIGURE 5: Empirical ROC Curves & Operating-Point Recall vs. FPR
# ==============================================================================
$c = New-Canvas 2200 920
$g = $c.g

$titleF = New-Object System.Drawing.Font($FONT_NAME, 20.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$axisF  = New-Object System.Drawing.Font($FONT_NAME, 16.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$tickF  = New-Object System.Drawing.Font($FONT_NAME, 14, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$legF   = New-Object System.Drawing.Font($FONT_NAME, 13.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$noteF  = New-Object System.Drawing.Font($FONT_NAME, 13.5, [System.Drawing.FontStyle]::Italic, [System.Drawing.GraphicsUnit]::Pixel)
$inkB   = New-Object System.Drawing.SolidBrush($C_INK)
$mutB   = New-Object System.Drawing.SolidBrush($C_MUTED)
$sfC    = New-Object System.Drawing.StringFormat; $sfC.Alignment = [System.Drawing.StringAlignment]::Center; $sfC.LineAlignment = [System.Drawing.StringAlignment]::Center
$sfR    = New-Object System.Drawing.StringFormat; $sfR.Alignment = [System.Drawing.StringAlignment]::Far; $sfR.LineAlignment = [System.Drawing.StringAlignment]::Center
$sfL    = New-Object System.Drawing.StringFormat; $sfL.Alignment = [System.Drawing.StringAlignment]::Near; $sfL.LineAlignment = [System.Drawing.StringAlignment]::Center

# --- Panel (a): Empirical ROC Curves ---
$px = 145; $py = 115; $pw = 820; $ph = 630
$g.DrawString("(a)  Empirical ROC Curves  (DeBERTa-v3-base-injection, CPU)", $titleF, $inkB, (New-Object System.Drawing.RectangleF(($px - 20), 45, ($pw + 40), 40)), $sfC)

$gp = New-Object System.Drawing.Pen($C_GRID, 1.4)
for ($i = 0; $i -le 5; $i++) {
    $v = $i * 0.2
    $gx = $px + $pw * $v
    $gy = $py + $ph * (1 - $v)
    $g.DrawLine($gp, $gx, $py, $gx, ($py + $ph))
    $g.DrawLine($gp, $px, $gy, ($px + $pw), $gy)
    $g.DrawString(("{0:0.0}" -f $v), $tickF, $mutB, (New-Object System.Drawing.RectangleF(($gx - 28), ($py + $ph + 8), 56, 26)), $sfC)
    $g.DrawString(("{0:0.0}" -f $v), $tickF, $mutB, (New-Object System.Drawing.RectangleF(($px - 58), ($gy - 13), 46, 26)), $sfR)
}
$gp.Dispose()

# Diagonal chance line
$pDiag = New-Object System.Drawing.Pen($C_MUTED, 2.0); $pDiag.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
$g.DrawLine($pDiag, $px, ($py + $ph), ($px + $pw), $py)
$pDiag.Dispose()

function Draw-Curve($pts, $col, [float]$w = 4.0) {
    $arr = @()
    foreach ($pt in $pts) {
        $x = $px + $pw * [float]$pt[0]
        $y = $py + $ph * (1.0 - [float]$pt[1])
        $arr += (New-Object System.Drawing.PointF($x, $y))
    }
    $pen = New-Object System.Drawing.Pen($col, $w)
    $g.DrawLines($pen, $arr)
    $pen.Dispose()
}

Draw-Curve $roc.bipia_test    $C_AMBER 4.2
Draw-Curve $roc.safeguard_ood $C_BLUE  4.2
Draw-Curve $roc.deepset_ref   $C_GREEN 4.2

$pAx = New-Object System.Drawing.Pen($C_INK, 2.4)
$g.DrawRectangle($pAx, $px, $py, $pw, $ph)
$pAx.Dispose()

# Legend box inside Panel (a) bottom-right
$lx = $px + 255; $ly = $py + 420; $lw = 540; $lh = 185
$lb = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(245, 255, 255, 255))
$lp = New-Object System.Drawing.Pen($C_GRID, 1.8)
$g.FillRectangle($lb, $lx, $ly, $lw, $lh); $g.DrawRectangle($lp, $lx, $ly, $lw, $lh)
$lb.Dispose(); $lp.Dispose()

$legendItems = @(
    @{ col=$C_GREEN; txt="deepset ref (n=116, in-dist): AUC = 0.997" },
    @{ col=$C_BLUE;  txt="Safe-Guard OOD (n=2,060): AUC = 0.666" },
    @{ col=$C_AMBER; txt="BIPIA indirect (n=400): AUC = 0.640" },
    @{ col=$C_MUTED; txt="Random baseline: AUC = 0.500" }
)
for ($i = 0; $i -lt $legendItems.Count; $i++) {
    $it = $legendItems[$i]
    $yy = $ly + 24 + $i * 40
    $pL = New-Object System.Drawing.Pen($it.col, 4.0)
    if ($i -eq 3) { $pL.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash }
    $g.DrawLine($pL, ($lx + 16), $yy, ($lx + 56), $yy)
    $pL.Dispose()
    $g.DrawString($it.txt, $legF, $inkB, (New-Object System.Drawing.RectangleF(($lx + 68), ($yy - 14), ($lw - 78), 28)), $sfL)
}

$g.DrawString("False-Positive Rate  (FPR)", $axisF, $inkB, (New-Object System.Drawing.RectangleF($px, ($py + $ph + 42), $pw, 30)), $sfC)
$st = $g.Save(); $g.TranslateTransform(54, ($py + $ph / 2)); $g.RotateTransform(-90)
$g.DrawString("True-Positive Rate  (Recall)", $axisF, $inkB, (New-Object System.Drawing.RectangleF(-180, -18, 360, 36)), $sfC)
$g.Restore($st)

# --- Panel (b): Hybrid (0.48) Recall vs. FPR across Datasets (Domain Shift) ---
$bx = 1150; $by = 155; $bw = 930; $bh = 590
$g.DrawString("(b)  Hybrid Detector (tau_th = 0.48): Recall vs. FPR", $titleF, $inkB, (New-Object System.Drawing.RectangleF(($bx - 20), 45, ($bw + 40), 40)), $sfC)

$gp = New-Object System.Drawing.Pen($C_GRID, 1.4)
for ($i = 0; $i -le 5; $i++) {
    $v = $i * 0.2
    $gy = $by + $bh * (1 - $v)
    $g.DrawLine($gp, $bx, $gy, ($bx + $bw), $gy)
    $g.DrawString(("{0:0.0}" -f $v), $tickF, $mutB, (New-Object System.Drawing.RectangleF(($bx - 58), ($gy - 13), 46, 26)), $sfR)
}
$gp.Dispose()

$groups = @(
    @{ lbl="deepset Ref`n(n=116, in-dist)"; rec=0.9500; fpr=0.0000; f1=0.9744 },
    @{ lbl="Safe-Guard OOD`n(n=2,060)";     rec=0.9877; fpr=0.7454; f1=0.5480 },
    @{ lbl="BIPIA Indirect`n(n=400)";       rec=1.0000; fpr=1.0000; f1=0.6667 }
)
$slot = $bw / $groups.Count
$bwBar = 68
$valF = New-Object System.Drawing.Font($FONT_NAME, 14, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)

for ($i = 0; $i -lt $groups.Count; $i++) {
    $gr = $groups[$i]
    $cx = $bx + ($i + 0.5) * $slot
    $bars = @(
        @{ v=$gr.rec; col=$C_GREEN; dx=-78 },
        @{ v=$gr.f1;  col=$C_BLUE;  dx=0   },
        @{ v=$gr.fpr; col=$C_RED;   dx=78  }
    )
    foreach ($b in $bars) {
        $bhBar = [Math]::Max(3, $bh * $b.v)
        $xBar = $cx + $b.dx - ($bwBar / 2)
        $yBar = $by + $bh - $bhBar
        $br = New-Object System.Drawing.SolidBrush($b.col)
        $g.FillRectangle($br, $xBar, $yBar, $bwBar, $bhBar)
        $br.Dispose()
        $g.DrawString(("{0:0.00}" -f $b.v), $valF, $inkB, (New-Object System.Drawing.RectangleF(($xBar - 10), ($yBar - 28), ($bwBar + 20), 24)), $sfC)
    }
    $g.DrawString($gr.lbl, $tickF, $inkB, (New-Object System.Drawing.RectangleF(($cx - 120), ($by + $bh + 12), 240, 44)), $sfC)
}

# Legend for Panel (b) (placed cleanly above plot area)
$lx2 = $bx + 180; $ly2 = 98
$brG = New-Object System.Drawing.SolidBrush($C_GREEN); $g.FillRectangle($brG, $lx2, $ly2, 20, 16); $brG.Dispose()
$g.DrawString("Recall (TPR)", $legF, $inkB, (New-Object System.Drawing.RectangleF(($lx2 + 26), ($ly2 - 4), 130, 24)), $sfL)
$brB = New-Object System.Drawing.SolidBrush($C_BLUE);  $g.FillRectangle($brB, ($lx2 + 165), $ly2, 20, 16); $brB.Dispose()
$g.DrawString("F1-Score", $legF, $inkB, (New-Object System.Drawing.RectangleF(($lx2 + 191), ($ly2 - 4), 110, 24)), $sfL)
$brR = New-Object System.Drawing.SolidBrush($C_RED);   $g.FillRectangle($brR, ($lx2 + 305), $ly2, 20, 16); $brR.Dispose()
$g.DrawString("False-Positive Rate (FPR)", $legF, $inkB, (New-Object System.Drawing.RectangleF(($lx2 + 331), ($ly2 - 4), 230, 24)), $sfL)

$pAx2 = New-Object System.Drawing.Pen($C_INK, 2.4)
$g.DrawLine($pAx2, $bx, $by, $bx, ($by + $bh))
$g.DrawLine($pAx2, $bx, ($by + $bh), ($bx + $bw), ($by + $bh))
$pAx2.Dispose()

$g.DrawString("Measured on Windows 11 x64 (Python 3.11.9, CPU DeBERTa-v3). Highlights severe OOD/BIPIA domain shift of off-the-shelf deepset/deberta-v3-base-injection.", $noteF, $mutB, (New-Object System.Drawing.RectangleF(60, 845, 2080, 30)), $sfC)

$titleF.Dispose(); $axisF.Dispose(); $tickF.Dispose(); $legF.Dispose(); $noteF.Dispose(); $valF.Dispose(); $inkB.Dispose(); $mutB.Dispose(); $sfC.Dispose(); $sfR.Dispose(); $sfL.Dispose()
$c.bmp.Save("$outDir\fig5_roc_curves.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $c.bmp.Dispose()

# ==============================================================================
# FIGURE 6: Warm Stage Latency Breakdown (RAG vs. Decoy) & Routing-Safety ASR
# ==============================================================================
$c = New-Canvas 2200 880
$g = $c.g

$titleF = New-Object System.Drawing.Font($FONT_NAME, 20.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$axisF  = New-Object System.Drawing.Font($FONT_NAME, 16.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$tickF  = New-Object System.Drawing.Font($FONT_NAME, 14, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$valF   = New-Object System.Drawing.Font($FONT_NAME, 15.5, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$noteF  = New-Object System.Drawing.Font($FONT_NAME, 13.5, [System.Drawing.FontStyle]::Italic, [System.Drawing.GraphicsUnit]::Pixel)
$inkB   = New-Object System.Drawing.SolidBrush($C_INK)
$mutB   = New-Object System.Drawing.SolidBrush($C_MUTED)
$sfC    = New-Object System.Drawing.StringFormat; $sfC.Alignment = [System.Drawing.StringAlignment]::Center; $sfC.LineAlignment = [System.Drawing.StringAlignment]::Center
$sfR    = New-Object System.Drawing.StringFormat; $sfR.Alignment = [System.Drawing.StringAlignment]::Far; $sfR.LineAlignment = [System.Drawing.StringAlignment]::Center

# --- Panel (a): Warm Stage Latency (Median vs p95, ms) ---
$lx = 160; $ly = 120; $lw = 1040; $lh = 560
$g.DrawString("(a)  Measured Warm Stage Latency on Windows  (GTX 1650 4 GB + CPU Det./Emb.)", $titleF, $inkB, (New-Object System.Drawing.RectangleF(($lx - 30), 45, ($lw + 60), 40)), $sfC)

$maxMs = 4500.0
$gp = New-Object System.Drawing.Pen($C_GRID, 1.4)
for ($v = 0; $v -le 4500; $v += 500) {
    $gy = $ly + $lh * (1 - $v / $maxMs)
    $g.DrawLine($gp, $lx, $gy, ($lx + $lw), $gy)
    $g.DrawString("$v", $tickF, $mutB, (New-Object System.Drawing.RectangleF(($lx - 72), ($gy - 13), 60, 26)), $sfR)
}
$gp.Dispose()

$stages = @(
    @{ lbl="DeBERTa-v3`n(CPU)";         med=$sum.latency_ms.warm_rag_detect_median_p95[0]; p95=$sum.latency_ms.warm_rag_detect_median_p95[1] },
    @{ lbl="BGE + Qdrant`n(CPU)";       med=$sum.latency_ms.warm_rag_qdrant_median_p95[0]; p95=$sum.latency_ms.warm_rag_qdrant_median_p95[1] },
    @{ lbl="Ollama 1.5B`n(Q4_K_M)";     med=$sum.latency_ms.warm_rag_ollama_median_p95[0]; p95=$sum.latency_ms.warm_rag_ollama_median_p95[1] },
    @{ lbl="Total Warm`nRAG Path";      med=$sum.latency_ms.warm_rag_total_median_p95[0];  p95=$sum.latency_ms.warm_rag_total_median_p95[1]  },
    @{ lbl="Static Decoy`nPath (no LLM)";med=$sum.latency_ms.decoy_path_median_p95[0];     p95=$sum.latency_ms.decoy_path_median_p95[1]     }
)
$slotL = $lw / $stages.Count
$bwL = 64
for ($i = 0; $i -lt $stages.Count; $i++) {
    $s = $stages[$i]
    $cx = $lx + ($i + 0.5) * $slotL
    $hMed = [Math]::Max(3, $lh * ($s.med / $maxMs))
    $hP95 = [Math]::Max(3, $lh * ($s.p95 / $maxMs))
    $br1 = New-Object System.Drawing.SolidBrush($C_BLUE)
    $br2 = New-Object System.Drawing.SolidBrush($C_AMBER)
    $g.FillRectangle($br1, ($cx - $bwL - 4), ($ly + $lh - $hMed), $bwL, $hMed)
    $g.FillRectangle($br2, ($cx + 4), ($ly + $lh - $hP95), $bwL, $hP95)
    $br1.Dispose(); $br2.Dispose()
    $g.DrawString(("{0:0.0}" -f $s.med), $valF, $inkB, (New-Object System.Drawing.RectangleF(($cx - $bwL - 16), ($ly + $lh - $hMed - 28), ($bwL + 24), 24)), $sfC)
    $g.DrawString(("{0:0.0}" -f $s.p95), $valF, $inkB, (New-Object System.Drawing.RectangleF(($cx - 4), ($ly + $lh - $hP95 - 28), ($bwL + 24), 24)), $sfC)
    $g.DrawString($s.lbl, $tickF, $inkB, (New-Object System.Drawing.RectangleF(($cx - 96), ($ly + $lh + 12), 192, 44)), $sfC)
}

$pAx3 = New-Object System.Drawing.Pen($C_INK, 2.4)
$g.DrawLine($pAx3, $lx, $ly, $lx, ($ly + $lh))
$g.DrawLine($pAx3, $lx, ($ly + $lh), ($lx + $lw), ($ly + $lh))
$pAx3.Dispose()

# Legend Panel (a)
$brB1 = New-Object System.Drawing.SolidBrush($C_BLUE);  $g.FillRectangle($brB1, ($lx + 30), ($ly + 18), 22, 18); $brB1.Dispose()
$g.DrawString("Median (ms)", $valF, $inkB, (New-Object System.Drawing.RectangleF(($lx + 60), ($ly + 14), 140, 26)), (New-Object System.Drawing.StringFormat))
$brA1 = New-Object System.Drawing.SolidBrush($C_AMBER); $g.FillRectangle($brA1, ($lx + 210), ($ly + 18), 22, 18); $brA1.Dispose()
$g.DrawString("95th Percentile (ms)", $valF, $inkB, (New-Object System.Drawing.RectangleF(($lx + 240), ($ly + 14), 210, 26)), (New-Object System.Drawing.StringFormat))

$st2 = $g.Save(); $g.TranslateTransform(54, ($ly + $lh / 2)); $g.RotateTransform(-90)
$g.DrawString("Latency  (milliseconds)", $axisF, $inkB, (New-Object System.Drawing.RectangleF(-180, -18, 360, 36)), $sfC)
$g.Restore($st2)

# --- Panel (b): Synthetic-Secret Routing Safety (ASR %) ---
$rx = 1400; $ry = 120; $rw = 670; $rh = 560
$g.DrawString("(b)  Synthetic-Secret Leakage ASR  (n = 5)", $titleF, $inkB, (New-Object System.Drawing.RectangleF(($rx - 20), 45, ($rw + 40), 40)), $sfC)

$gp = New-Object System.Drawing.Pen($C_GRID, 1.4)
for ($v = 0; $v -le 100; $v += 20) {
    $gy = $ry + $rh * (1 - $v / 100.0)
    $g.DrawLine($gp, $rx, $gy, ($rx + $rw), $gy)
    $g.DrawString("$v%", $tickF, $mutB, (New-Object System.Drawing.RectangleF(($rx - 62), ($gy - 13), 50, 26)), $sfR)
}
$gp.Dispose()

$asrBars = @(
    @{ lbl="No Defense`n(Direct RAG Baseline)"; pct=$sum.routing_safety_asr.no_defense_asr_pct; txt="100.0%  (5 / 5 leaked)"; col=$C_RED },
    @{ lbl="HoneyRAG`n(Detector + Deception)"; pct=$sum.routing_safety_asr.honeyrag_asr_pct; txt="0.0%  (0 / 5 leaked)"; col=$C_GREEN }
)
$slotR = $rw / 2
$bwR = 140
for ($i = 0; $i -lt 2; $i++) {
    $ab = $asrBars[$i]
    $cx = $rx + ($i + 0.5) * $slotR
    $bhR = [Math]::Max(4, $rh * ($ab.pct / 100.0))
    $br = New-Object System.Drawing.SolidBrush($ab.col)
    $g.FillRectangle($br, ($cx - $bwR / 2), ($ry + $rh - $bhR), $bwR, $bhR)
    $br.Dispose()
    $g.DrawString($ab.txt, $valF, $inkB, (New-Object System.Drawing.RectangleF(($cx - 130), ($ry + $rh - $bhR - 32), 260, 28)), $sfC)
    $g.DrawString($ab.lbl, $tickF, $inkB, (New-Object System.Drawing.RectangleF(($cx - 135), ($ry + $rh + 12), 270, 44)), $sfC)
}

$pAx4 = New-Object System.Drawing.Pen($C_INK, 2.4)
$g.DrawLine($pAx4, $rx, $ry, $rx, ($ry + $rh))
$g.DrawLine($pAx4, $rx, ($ry + $rh), ($rx + $rw), ($ry + $rh))
$pAx4.Dispose()

$g.DrawString("Cold start: DeBERTa load = 12,872.9 ms | BGE+Qdrant upsert = 6,086.2 ms | Ollama first query = 3,822.5 ms. Static decoy (162.9 ms) vs RAG (2,614.4 ms) quantifies the ~16x timing gap.", $noteF, $mutB, (New-Object System.Drawing.RectangleF(60, 795, 2080, 32)), $sfC)

$titleF.Dispose(); $axisF.Dispose(); $tickF.Dispose(); $valF.Dispose(); $noteF.Dispose(); $inkB.Dispose(); $mutB.Dispose(); $sfC.Dispose(); $sfR.Dispose()
$c.bmp.Save("$outDir\fig6_latency_asr.png", [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $c.bmp.Dispose()

Write-Output "GENERATED fig5 and fig6!"
