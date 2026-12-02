param(
    [string]$docxPath,
    [string]$pdfPath = ""
)

$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $fullPath = [System.IO.Path]::GetFullPath($docxPath)
    $doc = $word.Documents.Open($fullPath)
    # wdStatisticPages = 2
    $pages = $doc.ComputeStatistics(2)
    Write-Host "DOCX: $docxPath"
    Write-Host "Page Count: $pages"
    
    if ($pdfPath -ne "") {
        $fullPdfPath = [System.IO.Path]::GetFullPath($pdfPath)
        # wdExportFormatPDF = 17
        $doc.ExportAsFixedFormat($fullPdfPath, 17)
        Write-Host "Exported PDF: $pdfPath"
    }
    
    # wdDoNotSaveChanges = 0
    $doc.Close(0)
} finally {
    $word.Quit()
}
