using App.Services;
using Xunit;

public class GreeterTests
{
    [Fact]
    public void ShoutWorks() => new Greeter().Shout("a");
}
