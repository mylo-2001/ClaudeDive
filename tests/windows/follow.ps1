Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$f=New-Object Windows.Forms.Form; $f.Text='Follow test'; $f.Size='500,360'; $f.StartPosition='Manual'; $f.Location='80,80'
$p=New-Object Windows.Forms.Panel; $p.AutoScroll=$true; $p.Location='10,10'; $p.Size='440,280'; $f.Controls.Add($p)
$b=New-Object Windows.Forms.Button; $b.Text='Here'; $b.Location='40,120'; $b.Size='140,34'; $p.Controls.Add($b)
$l=New-Object Windows.Forms.Label; $l.Text='end'; $l.Location='40,1200'; $p.Controls.Add($l)
$t=New-Object Windows.Forms.Timer; $t.Interval=40; $script:last=''
$t.Add_Tick({ $o=''; try{$o=[IO.File]::ReadAllText($env:F_ORDER)}catch{}; if($o -and $o -ne $script:last){ $script:last=$o; $w=$o.Split(' ')
  switch($w[1]){ 'move'{$f.Location="$($w[2]),$($w[3])"} 'scroll'{$p.AutoScrollPosition=New-Object Drawing.Point(0,[int]$w[2])} 'cover'{$script:g=New-Object Windows.Forms.Form; $g.StartPosition='Manual'; $g.Location=$f.Location; $g.Size='500,360'; $g.TopMost=$true; $g.Show()} 'uncover'{$g.Close()} 'min'{$f.WindowState='Minimized'} } } })
$t.Start(); [Windows.Forms.Application]::Run($f)
