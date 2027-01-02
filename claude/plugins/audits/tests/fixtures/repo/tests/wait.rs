use std::{thread, time::Duration};
#[test]
fn slow() {
    let s = "thread::sleep(Duration::from_secs(99))"; // thread::sleep(Duration::from_secs(98))
    thread::sleep(Duration::from_millis(1500));
    tokio::time::sleep(Duration::from_secs(2)).await;
}
