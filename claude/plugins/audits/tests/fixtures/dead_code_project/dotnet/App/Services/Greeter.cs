namespace App.Services;

public class Greeter : IDisposable
{
    public string Greet(string n) => Format(n);

    private string Format(string n) => n;

    public string Shout(string n) => n.ToUpper();

    private void Cleanup() { }

    public void Dispose() { }
}

public class CsvPlugin
{
    public void Run() { }
}
