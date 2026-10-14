param(
    [Parameter(Mandatory=$true)][int]$ShellProcessId,
    [string]$Command='',
    [switch]$ProbeOnly,
    [Parameter(Mandatory=$true)][string]$ReceiptPath
)
$ErrorActionPreference='Stop'
$targetShell=Get-Process -Id $ShellProcessId -ErrorAction Stop
if ($targetShell.ProcessName -ne 'powershell' -or $targetShell.MainWindowHandle -eq 0 -or $targetShell.MainWindowTitle -notmatch 'WYH\\fintrace-engineering') { throw 'TargetIsNotExistingEngineeringConsole' }
if ($Command.Contains("`r") -or $Command.Contains("`n")) { throw 'CommandMustBeOneLine' }
$bridgeSource=@'
using System;
using System.Runtime.InteropServices;
using System.Text;
public class FintraceEngineeringConsole {
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool FreeConsole();
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool AttachConsole(uint processId);
 [DllImport("kernel32.dll",SetLastError=true)] static extern IntPtr GetStdHandle(int kind);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool SetStdHandle(int kind,IntPtr handle);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern IntPtr CreateFile(string name,uint access,uint share,IntPtr security,uint creation,uint flags,IntPtr template);
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool CloseHandle(IntPtr handle);
 [StructLayout(LayoutKind.Sequential)] public struct Coord {public short X;public short Y;}
 [StructLayout(LayoutKind.Sequential)] public struct Rect {public short Left,Top,Right,Bottom;}
 [StructLayout(LayoutKind.Sequential)] public struct BufferInfo {public Coord Size,Cursor;public ushort Attributes;public Rect Window;public Coord Maximum;}
 [StructLayout(LayoutKind.Explicit,Size=20)] public struct InputRecord {
  [FieldOffset(0)] public ushort EventType;
  [FieldOffset(4)] public int KeyDown;
  [FieldOffset(8)] public ushort RepeatCount;
  [FieldOffset(10)] public ushort VirtualKey;
  [FieldOffset(12)] public ushort ScanCode;
  [FieldOffset(14)] public char Character;
  [FieldOffset(16)] public uint ControlState;
 }
 [DllImport("kernel32.dll",SetLastError=true)] static extern bool GetConsoleScreenBufferInfo(IntPtr handle,out BufferInfo info);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool ReadConsoleOutputCharacter(IntPtr handle,StringBuilder text,uint count,Coord start,out uint read);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool PeekConsoleInput(IntPtr handle,[Out] InputRecord[] records,uint count,out uint read);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool WriteConsoleInput(IntPtr handle,InputRecord[] records,uint count,out uint written);
 public class Result {public bool Attached;public int Error;public string PromptTail;public uint ReadCount;public int MarshalledLength;public uint EventsWritten;public string Status;}
 public static string BoundedText(StringBuilder text,uint count) {
  if(count>text.Length)throw new ArgumentOutOfRangeException("count");
  return text.ToString(0,(int)count);
 }
 public static Result Send(uint pid,string command,bool probeOnly) {
  var result=new Result();var oldInput=GetStdHandle(-10);var oldOutput=GetStdHandle(-11);var oldError=GetStdHandle(-12);
  FreeConsole();
  if(!AttachConsole(pid)){result.Error=Marshal.GetLastWin32Error();result.Status="AttachFailed";return result;}
  result.Attached=true;IntPtr input=new IntPtr(-1),output=new IntPtr(-1);
  try {
   output=CreateFile("CONOUT$",0x80000000,3,IntPtr.Zero,3,0,IntPtr.Zero);
   input=CreateFile("CONIN$",0xC0000000,3,IntPtr.Zero,3,0,IntPtr.Zero);
   BufferInfo info;if(!GetConsoleScreenBufferInfo(output,out info)){result.Error=Marshal.GetLastWin32Error();result.Status="ReadFailed";return result;}
   short startY=(short)Math.Max(0,info.Cursor.Y-2);uint count=(uint)Math.Min(4096,(info.Cursor.Y-startY)*info.Size.X+info.Cursor.X);
   var text=new StringBuilder((int)count);uint read;
   if(!ReadConsoleOutputCharacter(output,text,count,new Coord{X=0,Y=startY},out read)){result.Error=Marshal.GetLastWin32Error();result.Status="ReadFailed";return result;}
   // ReadConsoleOutputCharacter 不补 NUL；只取实际有效字符，忽略封送缓冲尾字。
   result.ReadCount=read;result.MarshalledLength=text.Length;result.PromptTail=BoundedText(text,read);
   if(!System.Text.RegularExpressions.Regex.IsMatch(result.PromptTail,@"PS [^>\r\n]+>\s*$")){result.Status="NoIdlePrompt";return result;}
   if(probeOnly){result.Status="IdlePrompt";return result;}
   var pending=new InputRecord[256];uint pendingCount;
   if(!PeekConsoleInput(input,pending,256,out pendingCount)){result.Error=Marshal.GetLastWin32Error();result.Status="PeekFailed";return result;}
   for(int n=0;n<pendingCount;n++)if(pending[n].EventType==1 && pending[n].KeyDown!=0){result.Status="PendingUserKey";return result;}
   string line=command+"\r";var events=new InputRecord[line.Length*2];
   for(int n=0;n<line.Length;n++){
    var item=new InputRecord{EventType=1,KeyDown=1,RepeatCount=1,Character=line[n],VirtualKey=(ushort)(line[n]=='\r'?13:0),ScanCode=(ushort)(line[n]=='\r'?28:0)};
    events[n*2]=item;item.KeyDown=0;events[n*2+1]=item;
   }
   uint written;if(!WriteConsoleInput(input,events,(uint)events.Length,out written)){result.Error=Marshal.GetLastWin32Error();result.Status="WriteFailed";return result;}
   result.EventsWritten=written;result.Status=written==events.Length?"Submitted":"PartialWrite";return result;
  } finally {if(input!=new IntPtr(-1))CloseHandle(input);if(output!=new IntPtr(-1))CloseHandle(output);FreeConsole();SetStdHandle(-10,oldInput);SetStdHandle(-11,oldOutput);SetStdHandle(-12,oldError);}
 }
}
'@
Add-Type -TypeDefinition $bridgeSource
$result=[FintraceEngineeringConsole]::Send([uint32]$ShellProcessId,$Command,[bool]$ProbeOnly)
[pscustomobject]@{at=[DateTimeOffset]::Now.ToString('o');target_process_id=$ShellProcessId;target_window_title=$targetShell.MainWindowTitle;command=$Command;result=$result} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $ReceiptPath -Encoding UTF8
Get-Content -LiteralPath $ReceiptPath
if ($ProbeOnly) { if ($result.Status -ne 'IdlePrompt') { exit 1 } }
elseif ($result.Status -ne 'Submitted') { exit 1 }
