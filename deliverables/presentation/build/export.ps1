param([string]$Deck, [string]$PngDir)
# Open a deck in PowerPoint, report slide count and media shapes, export PDF next to it and PNGs per slide.
$ErrorActionPreference = "Stop"
$deckPath = (Resolve-Path $Deck).Path
$pdf = [System.IO.Path]::ChangeExtension($deckPath, ".pdf")
$app = New-Object -ComObject PowerPoint.Application
try {
  $p = $app.Presentations.Open($deckPath, $true, $false, $false)   # read-only, untitled=false, no window
  "slides: " + $p.Slides.Count
  foreach ($s in $p.Slides) {
    foreach ($sh in $s.Shapes) {
      if ($sh.Type -eq 16) { "slide " + $s.SlideIndex + " media: " + $sh.Name + " length_ms=" + $sh.MediaFormat.Length + " size=" + [math]::Round($sh.Width) + "x" + [math]::Round($sh.Height) }
    }
  }
  $p.SaveAs($pdf, 32)          # ppSaveAsPDF
  "pdf: $pdf"
  New-Item -ItemType Directory -Force $PngDir | Out-Null
  $p.Export((Resolve-Path $PngDir).Path, "PNG", 1600, 900)
  $p.Close()
} finally { $app.Quit() }
