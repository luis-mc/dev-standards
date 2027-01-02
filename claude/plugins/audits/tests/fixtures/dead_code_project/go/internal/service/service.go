package service

import (
	"fmt"
	"net/http"
	"reflect"
)

type Widget struct{}

// Run is live: main calls it.
func Run() {
	fmt.Println(normalize("a"))
	w := Widget{}
	reflect.ValueOf(w).MethodByName("Export").Call(nil)
}

func normalize(s string) string { return s }

// Handler is live: main registers it.
func Handler(w http.ResponseWriter, r *http.Request) {}

// String is called by fmt through an interface.
func (w Widget) String() string { return "widget" }

// Export is only called through reflection.
func (w Widget) Export() {}

// Orphan has no caller at all.
func Orphan() {}

func unusedHelper() { normalize("x") }

// TestedOnly is called only from service_test.go.
func TestedOnly() int { return 1 }
