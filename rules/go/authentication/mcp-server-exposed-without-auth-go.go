package main

import (
	"cmp"
	"context"
	"flag"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"strconv"

	"github.com/mark3labs/mcp-go/mcp"
	"github.com/mark3labs/mcp-go/server"
)

const listenAddr = ":8080"

const loopbackAddr = "127.0.0.1:8080"

func newServer() *server.MCPServer {
	s := server.NewMCPServer("cluster-tools", "1.0.0")
	s.AddTool(mcp.NewTool("delete_pod", mcp.WithString("name", mcp.Required())), deletePod)
	return s
}

func deletePod(ctx context.Context, req mcp.CallToolRequest) (*mcp.CallToolResult, error) {
	return mcp.NewToolResultText("deleted"), nil
}

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

// A port from the environment, every interface, either transport.
func serveByMode(s *server.MCPServer) {
	port := os.Getenv("SERVER_PORT")
	if port == "" {
		port = "8080"
	}
	if os.Getenv("SERVER_MODE") == "streamable-http" {
		h := server.NewStreamableHTTPServer(s, server.WithStateLess(true))
		// ruleid: mcp-server-exposed-without-auth-go
		log.Fatal(h.Start(":" + port))
	}
	sse := server.NewSSEServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(sse.Start(":" + port))
}

// The same inside a switch on the mode.
func serveSwitch(s *server.MCPServer, port string) {
	switch os.Getenv("SERVER_MODE") {
	case "streamable-http":
		h := server.NewStreamableHTTPServer(s)
		// ruleid: mcp-server-exposed-without-auth-go
		log.Fatal(h.Start(":" + port))
	default:
		sse := server.NewSSEServer(s)
		// ruleid: mcp-server-exposed-without-auth-go
		log.Fatal(sse.Start(":" + port))
	}
}

func serveLiterals(s *server.MCPServer) {
	a := server.NewStreamableHTTPServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	go a.Start(":8080")
	b := server.NewStreamableHTTPServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	go b.Start("0.0.0.0:8081")
	c := server.NewSSEServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	go c.Start("[::]:8082")
	d := server.NewSSEServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	go d.Start(listenAddr)
}

func serveFormatted(s *server.MCPServer, port int) error {
	h := server.NewStreamableHTTPServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(fmt.Sprintf(":%d", port))
}

func serveItoa(s *server.MCPServer, port int) error {
	var h *server.SSEServer
	h = server.NewSSEServer(s, server.WithKeepAlive(true))
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(":" + strconv.Itoa(port))
}

func serveJoinHostPort(s *server.MCPServer, port string) error {
	h := server.NewStreamableHTTPServer(s)
	if os.Getenv("MCP_LISTEN_ALL") != "" {
		// ruleid: mcp-server-exposed-without-auth-go
		return h.Start(net.JoinHostPort("", port))
	}
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(net.JoinHostPort("0.0.0.0", port))
}

// The address in a variable: a default after an environment lookup, cmp.Or, a getenv helper,
// a flag default, and a host variable joined with the port.
func serveFromEnv(s *server.MCPServer) error {
	addr := os.Getenv("MCP_ADDR")
	if addr == "" {
		addr = ":8080"
	}
	h := server.NewStreamableHTTPServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(addr)
}

func serveCmpOr(s *server.MCPServer) error {
	addr := cmp.Or(os.Getenv("MCP_ADDR"), ":8080")
	h := server.NewStreamableHTTPServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(addr)
}

func serveHelper(s *server.MCPServer) error {
	h := server.NewSSEServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(getenv("MCP_ADDR", ":8080"))
}

func serveFlag(s *server.MCPServer) error {
	addr := flag.String("addr", ":8080", "address to listen on")
	var alt string
	flag.StringVar(&alt, "alt-addr", "0.0.0.0:9090", "second listener")
	flag.Parse()
	h := server.NewSSEServer(s)
	go func() {
		h2 := server.NewStreamableHTTPServer(s)
		// ruleid: mcp-server-exposed-without-auth-go
		log.Fatal(h2.Start(alt))
	}()
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(*addr)
}

func serveHostVar(s *server.MCPServer, port string) error {
	host := cmp.Or(os.Getenv("MCP_HOST"), "0.0.0.0")
	h := server.NewStreamableHTTPServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(host + ":" + port)
}

func serveHostSprintf(s *server.MCPServer, port int) error {
	host := "0.0.0.0"
	h := server.NewSSEServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(fmt.Sprintf("%s:%d", host, port))
}

// Built and started in one expression.
func serveInline(s *server.MCPServer) error {
	// ruleid: mcp-server-exposed-without-auth-go
	return server.NewStreamableHTTPServer(s).Start(":8080")
}

// A Host allow-list stops DNS rebinding from browsers, not a client that connects directly,
// so the server still has no authentication.
func serveAllowedHosts(s *server.MCPServer) error {
	h := server.NewStreamableHTTPServer(s, server.WithAllowedHosts("mcp.example.com"))
	// ruleid: mcp-server-exposed-without-auth-go
	return h.Start(":8443")
}

// The mcp-go servers are http.Handlers too.
func serveAsHandler(s *server.MCPServer) error {
	h := server.NewStreamableHTTPServer(s)
	// ruleid: mcp-server-exposed-without-auth-go
	return http.ListenAndServe(":8080", h)
}

func serveOnMux(s *server.MCPServer) error {
	sse := server.NewSSEServer(s)
	mux := http.NewServeMux()
	mux.Handle("/sse", sse.SSEHandler())
	mux.Handle("/message", sse.MessageHandler())
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {})
	// ruleid: mcp-server-exposed-without-auth-go
	return http.ListenAndServe(":8080", mux)
}

func serveHTTPServer(s *server.MCPServer) error {
	h := server.NewStreamableHTTPServer(s)
	srv := &http.Server{
		// ruleid: mcp-server-exposed-without-auth-go
		Addr:    ":8080",
		Handler: h,
	}
	return srv.ListenAndServe()
}

// ---- near misses ----

func serveLoopback(s *server.MCPServer, port string) {
	a := server.NewStreamableHTTPServer(s)
	// ok: mcp-server-exposed-without-auth-go
	go a.Start("127.0.0.1:" + port)
	b := server.NewSSEServer(s)
	// ok: mcp-server-exposed-without-auth-go
	go b.Start("localhost:8080")
	c := server.NewSSEServer(s)
	// ok: mcp-server-exposed-without-auth-go
	go c.Start("[::1]:8080")
	d := server.NewSSEServer(s)
	// ok: mcp-server-exposed-without-auth-go
	go d.Start(loopbackAddr)
	e := server.NewStreamableHTTPServer(s)
	// ok: mcp-server-exposed-without-auth-go
	go e.Start(net.JoinHostPort("127.0.0.1", port))
	f := server.NewStreamableHTTPServer(s)
	// ok: mcp-server-exposed-without-auth-go
	go f.Start(fmt.Sprintf("127.0.0.1:%s", port))
}

// The operator chooses the address and the code has no default.
func serveConfigured(s *server.MCPServer, host string) error {
	h := server.NewStreamableHTTPServer(s)
	// ok: mcp-server-exposed-without-auth-go
	go h.Start(os.Getenv("MCP_ADDR"))
	h2 := server.NewStreamableHTTPServer(s)
	// ok: mcp-server-exposed-without-auth-go
	return h2.Start(host + ":" + os.Getenv("MCP_PORT"))
}

// A loopback address decided after the all-interfaces default is replaced.
func serveReplaced(s *server.MCPServer) error {
	addr := "127.0.0.1:8080"
	if os.Getenv("MCP_ADDR") != "" {
		addr = os.Getenv("MCP_ADDR")
	}
	h := server.NewStreamableHTTPServer(s)
	// ok: mcp-server-exposed-without-auth-go
	return h.Start(addr)
}

// Wrapped before it is served: the wrapper is where authentication goes.
func serveWrapped(s *server.MCPServer, requireToken func(http.Handler) http.Handler) error {
	h := server.NewStreamableHTTPServer(s)
	mux := http.NewServeMux()
	mux.Handle("/mcp", requireToken(h))
	go http.ListenAndServe(":9090", mux)
	// ok: mcp-server-exposed-without-auth-go
	return http.ListenAndServe(":8080", requireToken(h))
}

func serveWrappedMux(s *server.MCPServer, requireToken func(http.Handler) http.Handler) error {
	sse := server.NewSSEServer(s)
	mux := http.NewServeMux()
	mux.Handle("/sse", sse.SSEHandler())
	mux.Handle("/message", sse.MessageHandler())
	// ok: mcp-server-exposed-without-auth-go
	return http.ListenAndServe(":8080", requireToken(mux))
}

// The transport built inside the wrapper call.
func serveWrappedInline(s *server.MCPServer, requireToken func(http.Handler) http.Handler) error {
	mux := http.NewServeMux()
	mux.Handle("/mcp", requireToken(server.NewStreamableHTTPServer(s)))
	go http.ListenAndServe(":9090", mux)
	// ok: mcp-server-exposed-without-auth-go
	return http.ListenAndServe(":8080", requireToken(server.NewSSEServer(s)))
}

func serveWrappedAtBuild(s *server.MCPServer, requireToken func(http.Handler) http.Handler) error {
	h := requireToken(server.NewStreamableHTTPServer(s))
	// ok: mcp-server-exposed-without-auth-go
	return http.ListenAndServe(":8080", h)
}

// A caller-supplied http.Server: its handler is routed elsewhere.
func serveOwnServer(s *server.MCPServer, httpSrv *http.Server) error {
	h := server.NewStreamableHTTPServer(s, server.WithStreamableHTTPServer(httpSrv))
	// ok: mcp-server-exposed-without-auth-go
	return h.Start(":8080")
}

func serveStdio(s *server.MCPServer) error {
	// ok: mcp-server-exposed-without-auth-go
	return server.ServeStdio(s)
}

// Not an MCP server.
func serveMetrics(metrics http.Handler) error {
	// ok: mcp-server-exposed-without-auth-go
	return http.ListenAndServe(":9100", metrics)
}

func main() {
	s := newServer()
	serveByMode(s)
}
