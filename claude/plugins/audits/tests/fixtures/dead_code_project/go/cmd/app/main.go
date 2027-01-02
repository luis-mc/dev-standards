package main

import (
	"net/http"

	"example.com/app/internal/service"
)

func main() {
	http.HandleFunc("/x", service.Handler)
	service.Run()
}
