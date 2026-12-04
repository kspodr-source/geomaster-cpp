#include "http_server.hpp"
#include "srs_engine.hpp"

#include <csignal>
#include <iostream>
#include <string>

static gm::HttpServer* g_server = nullptr;

static void handleSignal(int) {
    if (g_server) g_server->stop();
}

int main(int argc, char** argv) {
    std::string host = "127.0.0.1";
    int port = 8080;
    std::string countriesPath = "../data/countries.json";
    std::string savePath = "../progress.geomaster";

    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--host" && i + 1 < argc) host = argv[++i];
        else if (arg == "--port" && i + 1 < argc) port = std::stoi(argv[++i]);
        else if (arg == "--data" && i + 1 < argc) countriesPath = argv[++i];
        else if (arg == "--save" && i + 1 < argc) savePath = argv[++i];
    }

    try {
        gm::SrsEngine engine(countriesPath, savePath);
        gm::HttpServer server;
        g_server = &server;

        std::signal(SIGINT, handleSignal);
        std::signal(SIGTERM, handleSignal);

        server.route("GET", "/api/health", [](const gm::HttpRequest&) {
            gm::HttpResponse r;
            gm::Json j = gm::Json::object();
            j["status"] = "ok";
            j["engine"] = "GeoMaster C++17 SRS Backend";
            r.body = j.dump();
            return r;
        });

        server.route("GET", "/api/state", [&](const gm::HttpRequest&) {
            gm::HttpResponse r;
            r.body = engine.getStateSummary().dump();
            return r;
        });

        server.route("POST", "/api/settings", [&](const gm::HttpRequest& req) {
            gm::HttpResponse r;
            gm::Json body = gm::Json::parse(req.body.empty() ? "{}" : req.body);
            r.body = engine.updateSettings(body).dump();
            return r;
        });

        server.route("GET", "/api/question", [&](const gm::HttpRequest& req) {
            gm::HttpResponse r;
            std::string deck = req.queryParam("deck", "capital");
            r.body = engine.getQuestion(deck).dump();
            return r;
        });

        server.route("POST", "/api/answer", [&](const gm::HttpRequest& req) {
            gm::HttpResponse r;
            gm::Json body = gm::Json::parse(req.body.empty() ? "{}" : req.body);
            r.body = engine.submitAnswer(body).dump();
            return r;
        });

        server.route("POST", "/api/rate", [&](const gm::HttpRequest& req) {
            gm::HttpResponse r;
            gm::Json body = gm::Json::parse(req.body.empty() ? "{}" : req.body);
            r.body = engine.rateCard(body).dump();
            return r;
        });

        server.route("GET", "/api/stats", [&](const gm::HttpRequest&) {
            gm::HttpResponse r;
            r.body = engine.getStats().dump();
            return r;
        });

        server.route("GET", "/api/countries", [&](const gm::HttpRequest& req) {
            gm::HttpResponse r;
            r.body = engine.getCountries(req.queryParam("region", "ALL"), req.queryParam("q", "")).dump();
            return r;
        });

        server.route("GET", "/api/export/geomaster", [&](const gm::HttpRequest&) {
            gm::HttpResponse r;
            r.extraHeaders["Content-Disposition"] = "attachment; filename=\"progress.geomaster\"";
            r.body = engine.exportStateJson().dump(true);
            return r;
        });

        server.route("POST", "/api/import/geomaster", [&](const gm::HttpRequest& req) {
            gm::HttpResponse r;
            gm::Json body = gm::Json::parse(req.body);
            std::string uid = req.queryParam("uid", "");
            r.body = engine.importStateJson(body, uid).dump();
            return r;
        });

        server.route("GET", "/api/export/anki", [&](const gm::HttpRequest&) {
            gm::HttpResponse r;
            r.contentType = "text/csv; charset=utf-8";
            r.extraHeaders["Content-Disposition"] = "attachment; filename=\"GeoMaster_Anki_AllCountries.csv\"";
            r.body = engine.exportAnkiCsv();
            return r;
        });

        server.route("POST", "/api/reset", [&](const gm::HttpRequest& req) {
            gm::HttpResponse r;
            gm::Json body = req.body.empty() ? gm::Json::object() : gm::Json::parse(req.body);
            r.body = engine.resetProgress(body.get("uid").asString()).dump();
            return r;
        });

        server.route("POST", "/api/sync/merge", [&](const gm::HttpRequest& req) {
            gm::HttpResponse r;
            gm::Json body = gm::Json::parse(req.body.empty() ? "{}" : req.body);
            std::string uid = body.get("uid").asString();
            gm::Json remote = body.get("remoteState");
            r.body = engine.mergeRemoteState(remote, uid).dump();
            return r;
        });

        std::cout << "[GeoMaster C++ Backend] Running on http://" << host << ":" << port << std::endl;
        std::cout << "[GeoMaster C++ Backend] Countries DB: " << countriesPath << std::endl;
        std::cout << "[GeoMaster C++ Backend] Progress file: " << savePath << std::endl;

        if (!server.listen(host, port)) {
            std::cerr << "Failed to bind http://" << host << ":" << port << std::endl;
            return 1;
        }
    } catch (const std::exception& ex) {
        std::cerr << "Fatal error: " << ex.what() << std::endl;
        return 1;
    }
    return 0;
}
