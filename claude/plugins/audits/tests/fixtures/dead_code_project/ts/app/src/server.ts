import { listUsers } from "./routes/users";
import { formatDate } from "./util/format";
import { dispatch } from "./dynamic";

listUsers();
console.log(formatDate(new Date()));
dispatch("onCreate");
