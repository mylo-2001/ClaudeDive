Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$f=New-Object Windows.Forms.Form; $f.Text='ClaudeDive measure'; $f.Size='560,360'; $f.StartPosition='Manual'; $f.Location='60,60'
function Add($t,$n,$x,$y,$w){ $c=New-Object "Windows.Forms.$t"; $c.Name=$n; $c.AccessibleName=$n; if($t -ne 'TextBox'){$c.Text=$n}; $c.Location="$x,$y"; $c.Width=$w; $f.Controls.Add($c); $c }
$null=Add TextBox 'Customer' 20 20 220
$null=Add TextBox 'City' 20 60 220
$ok=Add Button 'Count' 20 110 120; $lab=Add Label 'counted 0' 300 110 200; $script:n=0; $ok.Add_Click({ $script:n++; $lab.Text="counted $($script:n)"; $lab.AccessibleName=$lab.Text })
$null=Add CheckBox 'Weekly' 20 160 120
$null=Add CheckBox 'Invoice by post' 20 200 200
[Windows.Forms.Application]::Run($f)
