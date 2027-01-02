using Microsoft.AspNetCore.Mvc;

namespace App.Controllers;

[ApiController]
public class ItemsController : ControllerBase
{
    [HttpGet("/items")]
    public IActionResult List() => Ok();
}
