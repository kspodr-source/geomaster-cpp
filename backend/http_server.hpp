#pragma once

#include <atomic>
#include <cctype>
#include <cstring>
#include <functional>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#ifdef _WIN32
  #include <winsock2.h>
  #include <ws2tcpip.h>
  #pragma comment(lib, "ws2_32.lib")
  using SocketHandle = SOCKET;
  #define GM_INVALID_SOCKET INVALID_SOCKET
  #define GM_CLOSE_SOCKET(s) closesocket(s)
#else
  #include <arpa/inet.h>
  #include <netinet/in.h>
  #include <sys/socket.h>
  #include <unistd.h>
  using SocketHandle = int;
  #define GM_INVALID_SOCKET (-1)
  #define GM_CLOSE_SOCKET(s) close(s)
#endif

namespace gm {

struct HttpRequest {
    std::string method;
    std::string path;
    std::map<std::string, std::string> query;
    std::map<std::string, std::string> headers;
    std::string body;

    std::string queryParam(const std::string& k, const std::string& def = "") const {
        auto it = query.find(k);
        return (it == query.end()) ? def : it->second;
    }
};

struct HttpResponse {
    int status = 200;
    std::string contentType = "application/json; charset=utf-8";
    std::string body;
    std::map<std::string, std::string> extraHeaders;
};

class HttpServer {
public:
    using Handler = std::function<HttpResponse(const HttpRequest&)>;

    void route(const std::string& method, const std::string& path, Handler h) {
        routes_[method + " " + path] = std::move(h);
    }

    void stop() {
        running_ = false;
        if (listenSock_ != GM_INVALID_SOCKET) {
            GM_CLOSE_SOCKET(listenSock_);
            listenSock_ = GM_INVALID_SOCKET;
        }
    }

    bool listen(const std::string& host, int port) {
#ifdef _WIN32
        WSADATA wsaData;
        if (WSAStartup(MAKEWORD(2, 2), &wsaData) != 0) return false;
#endif
        listenSock_ = ::socket(AF_INET, SOCK_STREAM, 0);
        if (listenSock_ == GM_INVALID_SOCKET) return false;

        int opt = 1;
#ifdef _WIN32
        setsockopt(listenSock_, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&opt), sizeof(opt));
#else
        setsockopt(listenSock_, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
#endif

        sockaddr_in addr{};
        addr.sin_family = AF_INET;
        addr.sin_port = htons(static_cast<uint16_t>(port));
        if (host == "0.0.0.0" || host.empty()) {
            addr.sin_addr.s_addr = INADDR_ANY;
        } else {
            inet_pton(AF_INET, host.c_str(), &addr.sin_addr);
        }

        if (::bind(listenSock_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) < 0) {
            GM_CLOSE_SOCKET(listenSock_);
            listenSock_ = GM_INVALID_SOCKET;
            return false;
        }
        if (::listen(listenSock_, 64) < 0) {
            GM_CLOSE_SOCKET(listenSock_);
            listenSock_ = GM_INVALID_SOCKET;
            return false;
        }

        running_ = true;
        while (running_) {
            sockaddr_in clientAddr{};
            socklen_t clientLen = sizeof(clientAddr);
            SocketHandle client = ::accept(listenSock_, reinterpret_cast<sockaddr*>(&clientAddr), &clientLen);
            if (client == GM_INVALID_SOCKET) {
                if (!running_) break;
                continue;
            }
            std::thread(&HttpServer::handleClient, this, client).detach();
        }
        return true;
    }

private:
    std::map<std::string, Handler> routes_;
    SocketHandle listenSock_ = GM_INVALID_SOCKET;
    std::atomic<bool> running_{false};

    static std::string urlDecode(const std::string& s) {
        std::string out;
        out.reserve(s.size());
        for (size_t i = 0; i < s.size(); ++i) {
            if (s[i] == '%' && i + 2 < s.size()) {
                auto hexVal = [](char c) -> int {
                    if (c >= '0' && c <= '9') return c - '0';
                    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
                    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
                    return -1;
                };
                int h1 = hexVal(s[i + 1]), h2 = hexVal(s[i + 2]);
                if (h1 >= 0 && h2 >= 0) {
                    out.push_back(static_cast<char>((h1 << 4) | h2));
                    i += 2;
                    continue;
                }
            } else if (s[i] == '+') {
                out.push_back(' ');
                continue;
            }
            out.push_back(s[i]);
        }
        return out;
    }

    static std::string statusText(int code) {
        switch (code) {
            case 200: return "OK";
            case 204: return "No Content";
            case 400: return "Bad Request";
            case 404: return "Not Found";
            case 405: return "Method Not Allowed";
            default: return "Internal Server Error";
        }
    }

    void handleClient(SocketHandle client) {
        std::string raw;
        char buf[4096];
        size_t headerEnd = std::string::npos;
        size_t contentLength = 0;

        while (true) {
            int n = static_cast<int>(::recv(client, buf, sizeof(buf), 0));
            if (n <= 0) break;
            raw.append(buf, static_cast<size_t>(n));
            if (headerEnd == std::string::npos) {
                headerEnd = raw.find("\r\n\r\n");
                if (headerEnd != std::string::npos) {
                    std::istringstream hs(raw.substr(0, headerEnd));
                    std::string line;
                    std::getline(hs, line); // request line
                    while (std::getline(hs, line)) {
                        if (!line.empty() && line.back() == '\r') line.pop_back();
                        size_t colon = line.find(':');
                        if (colon != std::string::npos) {
                            std::string k = line.substr(0, colon);
                            for (char& ch : k) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
                            std::string v = line.substr(colon + 1);
                            size_t first = v.find_first_not_of(" \t");
                            v = (first == std::string::npos) ? "" : v.substr(first);
                            if (k == "content-length") {
                                try { contentLength = static_cast<size_t>(std::stoull(v)); } catch (...) {}
                            }
                        }
                    }
                }
            }
            if (headerEnd != std::string::npos && raw.size() >= headerEnd + 4 + contentLength) {
                break;
            }
            if (raw.size() > 8 * 1024 * 1024) break; // 8 MB safety cap
        }

        if (headerEnd == std::string::npos) {
            GM_CLOSE_SOCKET(client);
            return;
        }

        HttpRequest req;
        std::istringstream hs(raw.substr(0, headerEnd));
        std::string reqLine;
        std::getline(hs, reqLine);
        if (!reqLine.empty() && reqLine.back() == '\r') reqLine.pop_back();
        {
            std::istringstream rls(reqLine);
            std::string target;
            rls >> req.method >> target;
            size_t qpos = target.find('?');
            if (qpos == std::string::npos) {
                req.path = urlDecode(target);
            } else {
                req.path = urlDecode(target.substr(0, qpos));
                std::string qs = target.substr(qpos + 1);
                std::istringstream qss(qs);
                std::string pair;
                while (std::getline(qss, pair, '&')) {
                    size_t eq = pair.find('=');
                    if (eq != std::string::npos) {
                        req.query[urlDecode(pair.substr(0, eq))] = urlDecode(pair.substr(eq + 1));
                    } else if (!pair.empty()) {
                        req.query[urlDecode(pair)] = "";
                    }
                }
            }
        }
        req.body = raw.substr(headerEnd + 4, contentLength);

        HttpResponse resp;
        if (req.method == "OPTIONS") {
            resp.status = 204;
            resp.body = "";
        } else {
            auto it = routes_.find(req.method + " " + req.path);
            if (it == routes_.end()) {
                resp.status = 404;
                resp.body = "{\"error\":\"Not found\"}";
            } else {
                try {
                    resp = it->second(req);
                } catch (const std::exception& ex) {
                    resp.status = 500;
                    resp.body = std::string("{\"error\":\"") + ex.what() + "\"}";
                }
            }
        }

        std::ostringstream oss;
        oss << "HTTP/1.1 " << resp.status << " " << statusText(resp.status) << "\r\n"
            << "Content-Type: " << resp.contentType << "\r\n"
            << "Content-Length: " << resp.body.size() << "\r\n"
            << "Access-Control-Allow-Origin: *\r\n"
            << "Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n"
            << "Access-Control-Allow-Headers: Content-Type\r\n"
            << "Connection: close\r\n";
        for (const auto& kv : resp.extraHeaders) {
            oss << kv.first << ": " << kv.second << "\r\n";
        }
        oss << "\r\n" << resp.body;

        std::string payload = oss.str();
        size_t sent = 0;
        while (sent < payload.size()) {
            int n = static_cast<int>(::send(client, payload.data() + sent, static_cast<int>(payload.size() - sent), 0));
            if (n <= 0) break;
            sent += static_cast<size_t>(n);
        }
        GM_CLOSE_SOCKET(client);
    }
};

} // namespace gm
