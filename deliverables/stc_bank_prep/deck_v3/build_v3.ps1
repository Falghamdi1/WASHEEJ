$ErrorActionPreference = 'Stop'
# Program Stage 8, S8-D4 (approved 19 Dec 2026): corrected deck v3 from v2, text-only run replacements from v3_text_map.json.
# WASHEEJ_Final_Submission.pptx and _v2.pptx stay untouched. Slide 1's name follows slide 9 (spelling decided in S8-D6, the user, 19 Dec 2026).
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$out  = 'C:\Users\falgh\Washeej\final_submission'
$src  = "$out\WASHEEJ_Final_Submission_v2.pptx"
$work = "$out\work"
$pptx = "$out\WASHEEJ_Final_Submission_v3.pptx"
$pdf  = "$out\WASHEEJ_Final_Submission_v3.pdf"
$png  = "$work\v3_png"
$map  = Get-Content "$here\v3_text_map.json" -Raw -Encoding UTF8 | ConvertFrom-Json

"source sha256 " + (Get-FileHash $src).Hash
Copy-Item $src "$work\v3_source_copy.pptx" -Force
New-Item -ItemType Directory -Force $png | Out-Null

function Get-TextShapes($shapes) {
    foreach ($sh in $shapes) {
        if ($sh.Type -eq 6) { Get-TextShapes $sh.GroupItems }      # msoGroup
        elseif ($sh.HasTextFrame) { $sh }
    }
}

$app = New-Object -ComObject PowerPoint.Application
$hits = @{}
try {
    $p = $app.Presentations.Open("$work\v3_source_copy.pptx", 0, 0, 0)
    foreach ($prop in $map.PSObject.Properties) {
        $slide = $p.Slides.Item([int]$prop.Name)
        $pairs = $prop.Value
        foreach ($sh in (Get-TextShapes $slide.Shapes)) {
            $tr = $sh.TextFrame.TextRange
            for ($i = $tr.Runs().Count; $i -ge 1; $i--) {
                $run = $tr.Runs($i)
                $t = $run.Text -replace "[`r`n]+$", ''
                $new = $pairs.PSObject.Properties[$t]
                if ($null -ne $new) {
                    $tail = $run.Text.Substring($t.Length)
                    $run.Text = $new.Value + $tail
                    $key = "$($prop.Name)|$t"
                    $hits[$key] = 1 + [int]$hits[$key]
                }
            }
        }
    }
    # The two bars on slide 7 drew 59.7% and 1.7% as proportions; with the corrected figures (points) they would mislead.
    # The only non-text change: remove them, and rename the card so its name no longer says early warning.
    $s7 = $p.Slides.Item(7)
    foreach ($n in 'Shape 7', 'Recall 59.7%', 'Shape 11', 'False alarm 1.7%') { $s7.Shapes.Item($n).Delete(); "removed slide 7: $n" }
    $s7.Shapes.Item('Early-warning metrics').Name = 'After-onset detection metrics'
    $expected = 0; foreach ($prop in $map.PSObject.Properties) { $expected += @($prop.Value.PSObject.Properties).Count }
    "replaced {0} distinct runs of {1} in the map" -f $hits.Count, $expected
    foreach ($prop in $map.PSObject.Properties) {
        foreach ($pair in $prop.Value.PSObject.Properties) {
            $k = "$($prop.Name)|$($pair.Name)"
            if (-not $hits.ContainsKey($k)) { "NOT FOUND slide $($prop.Name): $($pair.Name)" }
            elseif ($hits[$k] -ne 1) { "FOUND $($hits[$k]) times slide $($prop.Name): $($pair.Name)" }
        }
    }
    if ($hits.Count -ne $expected) { throw "map not fully applied; nothing saved" }
    $p.SaveAs($pptx)
    $p.SaveAs($pdf, 32)                         # ppSaveAsPDF
    foreach ($n in 1..$p.Slides.Count) { $p.Slides.Item($n).Export("$png\slide$n.png", 'PNG', 1600, 900) }
    $p.Close()
} finally { $app.Quit() }
"v3 pptx sha256 " + (Get-FileHash $pptx).Hash
"v3 pdf  sha256 " + (Get-FileHash $pdf).Hash
