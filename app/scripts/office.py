"""Word, Excel and PowerPoint asked directly: a table, slides or a text arrive in one go, without mouse or keyboard, and can be put back.
What a document of the person holds is never overwritten: when there is something already, a new document is made. Nothing is saved, printed or sent."""
from __future__ import annotations

import json
import re
import subprocess
import threading

import laptop
import screen as s
import shape

say = laptop.say
# Data comes in as JSON and is only ever put into cells and text boxes, never run.
SHELL = r"""
$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.Encoding]::UTF8; [Console]::OutputEncoding=New-Object Text.UTF8Encoding $false
function App($n){ try{ $a=[Runtime.InteropServices.Marshal]::GetActiveObject("$n.Application") }catch{ $a=New-Object -ComObject "$n.Application" }; $a.Visible=-1; $a }
function Rgb($h){ $v=[Convert]::ToInt32($h.Substring(1),16); (($v -band 255) -shl 16) -bor ($v -band 65280) -bor ($v -shr 16) }
function Cells($r,$v){ for($y=0;$y -lt $v.GetLength(0);$y++){ for($x=0;$x -lt $v.GetLength(1);$x++){ $r.Cells.Item($y+1,$x+1).Formula=[string]$v[$y,$x] } } }  # one by one and as text: Excel refuses a whole block here
$made=@{}; $k=0
while($null -ne ($l=[Console]::In.ReadLine())){
 try{
  $j=$l|ConvertFrom-Json; $k++; $new=$false; $where=''
  switch($j.do){
   'sheet'{
    $a=App 'Excel'; $w=$null; try{ if($a.Workbooks.Count){ $w=$a.ActiveSheet } }catch{}
    $rows=$j.rows.Count; $cols=($j.rows|%{$_.Count}|Measure-Object -Maximum).Maximum
    if($w){ $r=$w.Range($j.at).Resize($rows,$cols); if(-not $j.here -and $a.WorksheetFunction.CountA($w.UsedRange) -gt 0){ $w=$null } elseif($a.WorksheetFunction.CountA($r) -gt 0 -and -not $j.over){ throw 'FULL' } }
    if(-not $w){ $b=$a.Workbooks.Add(); $w=$b.ActiveSheet; $new=$true; $r=$w.Range($j.at).Resize($rows,$cols) }
    $old=New-Object 'object[,]' $rows,$cols; $arr=New-Object 'object[,]' $rows,$cols
    for($y=0;$y -lt $rows;$y++){ for($x=0;$x -lt $cols;$x++){ $was=[string]$r.Cells.Item($y+1,$x+1).Formula; $old[$y,$x]=$was; $c=$null; if($x -lt @($j.rows[$y]).Count){ $c=@($j.rows[$y])[$x] }
     $arr[$y,$x]=$(if($null -eq $c){$was}elseif($c -is [string]){$c}else{([double]$c).ToString('R',[Globalization.CultureInfo]::InvariantCulture)}) } }
    try{ Cells $r $arr }catch{ Cells $r $old; throw }  # never half a table
    if($j.head){ $r.Rows.Item(1).Font.Bold=$true; $r.Rows.Item(1).Interior.Color=(Rgb $j.color); $r.Rows.Item(1).Font.Color=16777215 }
    [void]$r.EntireColumn.AutoFit(); $made[$k]=@('sheet',$w,$r,$old,$new); $bad=0; foreach($c in $r.Cells){ if($c.Text -match '^#[A-Z/0!?]+'){ $bad++ } }; $where=$w.Parent.Name; $hwnd=$a.Hwnd }
   'slides'{
    $a=App 'PowerPoint'; $p=$null; try{ $p=$a.ActivePresentation }catch{}
    if($p -and -not $j.here){ $full=$false; foreach($q in $p.Slides){ foreach($h in $q.Shapes){ if(-not $h.HasTextFrame -or $h.TextFrame.HasText){ $full=$true } } }; if($full){ $p=$null } else { while($p.Slides.Count){ $p.Slides.Item(1).Delete() } } }
    if(-not $p){ $p=$a.Presentations.Add(-1); $new=$true }
    $ids=@(); $i=0; $col=Rgb $j.color; $bad=0; $there=@{}; foreach($z in $p.Slides){ $there[(@($z.Shapes|?{$_.HasTextFrame -and $_.TextFrame.HasText}|%{$_.TextFrame.TextRange.Text -replace '\s+',' '}) -join '|')]=1 }
    foreach($q in $j.slides){ if($there[(@(@([string]$q.title)+(@($q.points) -join "`r")|?{$_}|%{$_ -replace '\s+',' '}) -join '|')]){ continue }  # sent again although it is there
     $first=($i -eq 0 -and $p.Slides.Count -eq 0); $z=$p.Slides.Add($p.Slides.Count+1,$(if($first){1}else{2})); $ids+=$z.SlideID
     $z.Shapes.Item(1).TextFrame.TextRange.Text=[string]$q.title; $z.Shapes.Item(2).TextFrame.TextRange.Text=(@($q.points) -join "`r")
     $z.Shapes.Item(1).TextFrame.TextRange.Font.Bold=-1
     if($first){ $z.FollowMasterBackground=0; $z.Background.Fill.Solid(); $z.Background.Fill.ForeColor.RGB=$col; foreach($h in 1,2){ $z.Shapes.Item($h).TextFrame.TextRange.Font.Color.RGB=16777215 } }
     else{ $z.Shapes.Item(1).TextFrame.TextRange.Font.Color.RGB=$col; $bar=$z.Shapes.AddShape(1,0,0,14,$p.PageSetup.SlideHeight); $bar.Fill.ForeColor.RGB=$col; $bar.Line.Visible=0; $z.Shapes.Item(2).TextFrame2.AutoSize=2 }
     $i++ }
    $a.ActiveWindow.View.GotoSlide($p.Slides.Count-$i+1); $made[$k]=@('slides',$p,$ids,$null,$new); $where=$p.Name; $hwnd=$a.HWND }
   'doc'{
    $a=App 'Word'; $d=$null; try{ if($a.Documents.Count){ $d=$a.ActiveDocument } }catch{}
    if($d -and -not $j.here -and $d.Content.Text.Trim().Length){ $d=$null }
    if(-not $d){ $d=$a.Documents.Add(); $new=$true }; $bad=0
    $start=$d.Content.End-1; if($d.Content.Text.Trim().Length){ $d.Content.InsertParagraphAfter() }
    $n=0; foreach($q in $j.parts){ $r=$d.Range($d.Content.End-1,$d.Content.End-1); $r.InsertAfter([string]$q.text); $r.Style=@{h=-2;h2=-3;p=-1;li=-49}[[string]$q.as]; $n++; if($n -lt $j.parts.Count){ $r.InsertParagraphAfter() } }
    $made[$k]=@('doc',$d,$start,$null,$new); $where=$d.Name; $hwnd=$d.ActiveWindow.Hwnd; $d.ActiveWindow.ScrollIntoView($d.Range($start,$start)) }
   'change'{
    $a=App 'Word'; $d=$a.ActiveDocument; $rec=$a.UndoRecord; $rec.StartCustomRecord('ClaudeDive'); $hits=0
    try{ $r=$d.Content; $r.Find.ClearFormatting()
     while($hits -lt 500 -and $r.Find.Execute([string]$j.old,[bool]$j.case,$false)){ $r.Text=[string]$j.new; $r.Collapse(0); $hits++ } }finally{ $rec.EndCustomRecord() }
    if(-not $hits){ throw 'NONE' }; $made[$k]=@('change',$d); $where=$d.Name; $bad=0; $hwnd=$d.ActiveWindow.Hwnd }
   'back'{
    $m=$made[[int]$j.n]; if(-not $m){ throw 'GONE' }
    if($m[0] -eq 'sheet'){ Cells $m[2] $m[3]; $empty=$true; foreach($c in $m[3]){ if($c){ $empty=$false } }; if($empty){ $m[2].ClearFormats()|Out-Null } }
    if($m[0] -eq 'slides'){ foreach($i in $m[2]){ try{ $m[1].Slides.FindBySlideID($i).Delete() }catch{} } }
    if($m[0] -eq 'change'){ [void]$m[1].Undo(1) }
    if($m[0] -eq 'doc'){ [void]$m[1].Range($m[2],$m[1].Content.End-1).Delete() }
    $made.Remove([int]$j.n); $where='back'; $bad=0; $hwnd=0 } }
  [Console]::Out.WriteLine((@{ok=$true;n=$k;name=$where;new=$new;bad=$bad;hwnd=[int64]$hwnd}|ConvertTo-Json -Compress))
 }catch{ [Console]::Out.WriteLine((@{ok=$false;why=[string]$_.Exception.Message}|ConvertTo-Json -Compress)) }
}
"""
p: subprocess.Popen | None = None
lock = threading.Lock()


def ask(x: dict, wait: float = 30) -> dict:
    global p
    with lock:
        if not p or p.poll() is not None:
            if x["do"] == "back":
                return {"ok": False, "why": "GONE"}
            p = s.tie(subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", SHELL], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                       encoding="utf-8", creationflags=0x08000000))
        got: list[str] = []
        p.stdin.write(json.dumps(x) + "\n")  # only plain letters: everything else is written as \\u....
        p.stdin.flush()
        t = threading.Thread(target=lambda: got.append(p.stdout.readline()), daemon=True)
        t.start()
        t.join(wait)
        if not got or not got[0].strip():
            p.kill()
            p = None
            raise s.Stop(say("Το Office δεν απαντά. Ίσως έχει ανοιχτή μια ερώτηση", "Office does not answer. Perhaps it shows a question"))
        return json.loads(got[0])


def put(step: dict, here: bool) -> tuple[str, int, object]:
    """(what to tell Claude, the window, the way back). `here`: the person wants it in the open document."""
    try:
        x = shape.clean(step, here)
    except shape.Wrong as e:
        raise s.Stop(str(e)) from None
    except shape.Outside:
        raise s.Stop(say("Αυτός ο τύπος βγαίνει έξω από το φύλλο, δεν τον βάζω", "That formula reaches out of the sheet, I leave it out")) from None
    got = ask(x)
    if not got["ok"]:
        return shape.told(got), 0, None
    n = got["n"]
    return shape.told(got), int(got["hwnd"]), lambda: ask({"do": "back", "n": n})["ok"]


def change(old: str, new: str) -> int:
    """Every place of these words in the open Word document; the formatting stays. 0: not there."""
    if not old.strip() or len(old) > 250:  # Word looks for no more
        return 0
    got = ask({"do": "change", "old": old.replace("^", "^^"), "new": new, "case": True})
    if not got["ok"] and got["why"] != "NONE":
        raise s.Stop(say("Το Word δεν το δέχτηκε: ", "Word refused: ") + got["why"][:90])
    return got["n"] if got["ok"] else 0
