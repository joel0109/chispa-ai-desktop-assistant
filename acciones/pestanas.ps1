# Lista ventanas con pestañas y activa la que se le indique por la entrada: una línea con el número.
[Console]::OutputEncoding = [Console]::InputEncoding = New-Object Text.UTF8Encoding $false
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$A = [Windows.Automation.AutomationElement]
$tab = New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty, [Windows.Automation.ControlType]::TabItem)
$todas = @(); $sale = @()
foreach ($h in $args) {
    try {
        $v = $A::FromHandle([IntPtr][long]$h)
        $t = $v.FindAll('Descendants', $tab)
        if ($t.Count -eq 0) { Start-Sleep -Milliseconds 350; $t = $v.FindAll('Descendants', $tab) }   # el navegador arma su árbol al primer pedido
        foreach ($x in $t) { $sale += @{ n = $todas.Count; hwnd = [long]$h; nombre = $x.Current.Name }; $todas += $x }
    } catch { }
}
[Console]::Out.WriteLine((ConvertTo-Json -Compress -InputObject @($sale)))
$i = [Console]::In.ReadLine()
if ($i -match '^\d+$') {
    $x = $todas[[int]$i]; $p = $null
    if ($x.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern, [ref]$p)) { $p.Select(); 'bien' }
    elseif ($x.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern, [ref]$p)) { $p.Invoke(); 'bien' }
    else { 'sin patron' }
}