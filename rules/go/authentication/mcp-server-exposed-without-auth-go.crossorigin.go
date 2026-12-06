package main

import (
	"context"
	"log"
	"net/http"

	"github.com/modelcontextprotocol/go-sdk/auth"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

// Cross-origin protection (Go 1.25 net/http) rejects cross-site browser requests only. A
// direct client sends no Origin or Sec-Fetch-Site header and passes, so a handler wrapped in it
// is still unauthenticated.

var notes = mcp.NewServer(&mcp.Implementation{Name: "notes", Version: "0.3.0"}, nil)

func serveInline() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", http.NewCrossOriginProtection().Handler(h)))
}

func serveInlineConstructor() {
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", http.NewCrossOriginProtection().Handler(
		mcp.NewSSEHandler(func(*http.Request) *mcp.Server { return notes }, nil))))
}

func serveProtectionVar() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	cop := http.NewCrossOriginProtection()
	if err := cop.AddTrustedOrigin("https://notes.example.com"); err != nil {
		log.Fatal(err)
	}
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", cop.Handler(h)))
}

func serveReassigned() {
	var h http.Handler = mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	h = http.NewCrossOriginProtection().Handler(h)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", h))
}

func serveReassignedVar() {
	var h http.Handler
	h = mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	originCheck := http.NewCrossOriginProtection()
	h = originCheck.Handler(h)
	srv := &http.Server{
		// ruleid: mcp-server-exposed-without-auth-go
		Addr:    "0.0.0.0:8443",
		Handler: h,
	}
	log.Fatal(srv.ListenAndServeTLS("cert.pem", "key.pem"))
}

func serveNewVar() {
	mcpHandler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	protected := http.NewCrossOriginProtection().Handler(mcpHandler)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", protected))
}

func serveNewVarOnMux() {
	mcpHandler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	originProtection := http.NewCrossOriginProtection()
	endpoint := originProtection.Handler(mcpHandler)
	m := http.NewServeMux()
	m.Handle("/mcp", endpoint)
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", m))
}

func serveOnMux() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	m := http.NewServeMux()
	m.Handle("/mcp", http.NewCrossOriginProtection().Handler(h))
	srv := &http.Server{
		// ruleid: mcp-server-exposed-without-auth-go
		Addr:    ":8080",
		Handler: m,
	}
	log.Fatal(srv.ListenAndServe())
}

func serveOnMuxVar() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	cop := http.NewCrossOriginProtection()
	m := http.NewServeMux()
	m.Handle("/mcp", cop.Handler(h))
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", m))
}

func serveMuxWrapped() {
	m := http.NewServeMux()
	m.Handle("/mcp", mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil))
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", http.NewCrossOriginProtection().Handler(m)))
}

func serveMuxWrappedVar() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	m := http.NewServeMux()
	m.Handle("/mcp", h)
	cop := http.NewCrossOriginProtection()
	// ruleid: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", cop.Handler(m)))
}

// ---- near misses ----

func verify(ctx context.Context, token string, req *http.Request) (*auth.TokenInfo, error) {
	return nil, auth.ErrInvalidToken
}

// Bearer-token middleware inside the cross-origin check.
func serveBearerInside() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", http.NewCrossOriginProtection().Handler(auth.RequireBearerToken(verify, nil)(h))))
}

// Bearer-token middleware after the cross-origin check.
func serveBearerAfter() {
	var h http.Handler = mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	h = http.NewCrossOriginProtection().Handler(h)
	h = auth.RequireBearerToken(verify, nil)(h)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", h))
}

// Bearer-token middleware before the cross-origin check.
func serveBearerBefore() {
	var h http.Handler = mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	h = auth.RequireBearerToken(verify, nil)(h)
	h = http.NewCrossOriginProtection().Handler(h)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", h))
}

func serveNewVarBearer() {
	mcpHandler := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	protected := http.NewCrossOriginProtection().Handler(mcpHandler)
	protected = auth.RequireBearerToken(verify, nil)(protected)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", protected))
}

func serveNewVarBearerFirst() {
	var mcpHandler http.Handler = mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	mcpHandler = auth.RequireBearerToken(verify, nil)(mcpHandler)
	protected := http.NewCrossOriginProtection().Handler(mcpHandler)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", protected))
}

// Some other handler wrapped in the check, next to an MCP handler on loopback.
func serveOtherHandler(upload http.Handler) {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	go http.ListenAndServe("127.0.0.1:8081", h)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe(":8080", http.NewCrossOriginProtection().Handler(upload)))
}

func serveLoopback() {
	h := mcp.NewStreamableHTTPHandler(func(*http.Request) *mcp.Server { return notes }, nil)
	// ok: mcp-server-exposed-without-auth-go
	log.Fatal(http.ListenAndServe("127.0.0.1:8080", http.NewCrossOriginProtection().Handler(h)))
}
