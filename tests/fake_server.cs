// 測試用的假伺服器。放在 PalServer.exe 時會啟動真正的 Shipping 程式；放在 Shipping 的位置時會佔住 UDP port。
using System;
using System.Diagnostics;
using System.IO;
using System.Net.Sockets;
using System.Threading;

class FakeServer {
  static void Main(string[] args) {
    string me = Process.GetCurrentProcess().MainModule.FileName;
    if (Path.GetFileName(me) == "PalServer.exe") {
      Process.Start(Path.Combine(Path.GetDirectoryName(me), @"Pal\Binaries\Win64\PalServer-Win64-Shipping-Cmd.exe"), string.Join(" ", args));
      return;
    }
    int port = 8211;
    foreach (string a in args) if (a.StartsWith("-port=")) port = int.Parse(a.Substring(6));
    new UdpClient(port);
    Thread.Sleep(Timeout.Infinite);
  }
}
