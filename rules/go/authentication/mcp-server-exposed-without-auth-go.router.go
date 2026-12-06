package main

import (
	"log"
	"net/http"

	"github.com/go-chi/chi/v5"
	"github.com/go-chi/chi/v5/middleware"
	"github.com/gorilla/mux"
	"github.com/mark3labs/mcp-go/server"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

var registry = mcp.NewServer(&mcp.Implementation{Name: "registry", Version: "2.1.0"}, nil)

var tools = server.NewMCPServer("cluster-tools", "1.0.0")

// Router-level middleware that only logs: the MCP route is still open.
func serveLogged() {
	r := chi.NewRouter()
	r.Use(middleware.Logger, middleware.Recoverer)
	r.Handle("/mcp", mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return registry }, nil))
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", r))
}

// chi: Mount a transport under a prefix.
func serveChiMount() {
	h := server.NewStreamableHTTPServer(tools)
	r := chi.NewRouter()
	r.Use(middleware.Logger)
	r.Mount("/mcp", h)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", r))
}

func serveChiMountInline() {
	r := chi.NewRouter()
	r.Mount("/mcp", server.NewStreamableHTTPServer(tools))
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", r))
}

// chi: one route per method.
func serveChiMethod() {
	h := server.NewStreamableHTTPServer(tools)
	r := chi.NewRouter()
	r.Method(http.MethodPost, "/mcp", h)
	r.Method(http.MethodGet, "/mcp", h)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", r))
}

// gorilla/mux: a path prefix route.
func serveGorillaPrefix() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return registry }, nil)
	r := mux.NewRouter()
	r.PathPrefix("/mcp").Handler(h)
	srv := &http.Server{
		Handler: r,
		// ruleid: mcp-server-exposed-without-auth-go
		Addr: ":8080",
	}
	log.Fatal(srv.ListenAndServe())
}

func serveGorillaPathMethods() {
	r := mux.NewRouter()
	r.Path("/mcp").Methods(http.MethodPost, http.MethodGet).Handler(mcp.NewSSEHandler(func(*http.Request) *mcp.Server { return registry }, nil))
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe("0.0.0.0:8080", r))
}

// The transport's ServeHTTP registered as a handler func.
func serveHandleFunc() {
	h := server.NewStreamableHTTPServer(tools)
	m := http.NewServeMux()
	m.HandleFunc("/mcp", h.ServeHTTP)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", m))
}

// ---- near misses ----

// Router-level authentication middleware covers every route on the router.
func serveAuthed(requireJWT func(http.Handler) http.Handler) {
	r := chi.NewRouter()
	r.Use(middleware.Logger)
	r.Use(requireJWT)
	r.Handle("/mcp", mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return registry }, nil))
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", r))
}

// chi: middleware for the MCP routes only, inline with With.
func serveChiWith(requireKey func(http.Handler) http.Handler) {
	h := server.NewStreamableHTTPServer(tools)
	r := chi.NewRouter()
	r.With(requireKey).Mount("/mcp", h)
	r.With(requireKey).Method(http.MethodPost, "/rpc", h)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", r))
}

// Mounted behind its own middleware.
func serveChiMountWrapped(requireKey func(http.Handler) http.Handler) {
	h := server.NewStreamableHTTPServer(tools)
	r := chi.NewRouter()
	r.Mount("/mcp", requireKey(h))
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", r))
}

// gorilla/mux on loopback.
func serveGorillaLoopback() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return registry }, nil)
	r := mux.NewRouter()
	r.PathPrefix("/mcp").Handler(h)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe("127.0.0.1:8080", r))
}
