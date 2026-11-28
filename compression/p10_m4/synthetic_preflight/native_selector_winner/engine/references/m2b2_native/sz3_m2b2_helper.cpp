#include <cmath>
#include <cstring>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

#include "SZ3/api/sz.hpp"

static std::vector<char> read_bytes(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) throw std::runtime_error("cannot open input: " + path);
  in.seekg(0, std::ios::end);
  const auto length = in.tellg();
  if (length < 0) throw std::runtime_error("cannot determine input length: " + path);
  in.seekg(0, std::ios::beg);
  std::vector<char> data(static_cast<size_t>(length));
  if (!data.empty() && !in.read(data.data(), static_cast<std::streamsize>(data.size())))
    throw std::runtime_error("short read: " + path);
  return data;
}

static void write_bytes(const std::string& path, const char* data, size_t length) {
  std::ofstream out(path, std::ios::binary);
  if (!out) throw std::runtime_error("cannot open output: " + path);
  if (length) out.write(data, static_cast<std::streamsize>(length));
  if (!out) throw std::runtime_error("write failed: " + path);
}

static std::string option(int argc, char** argv, const std::string& name) {
  for (int i = 2; i + 1 < argc; ++i)
    if (argv[i] == name) return argv[i + 1];
  throw std::invalid_argument("missing option " + name);
}

int main(int argc, char** argv) {
  try {
    if (argc < 2) throw std::invalid_argument("usage: sz3_m2b2_helper encode|decode options");
    const std::string operation = argv[1];
    if (operation == "encode") {
      const auto mode = option(argc, argv, "--mode");
      const auto input = option(argc, argv, "--input");
      const auto output = option(argc, argv, "--output");
      const auto n = static_cast<size_t>(std::stoull(option(argc, argv, "--samples")));
      const double bound = std::stod(option(argc, argv, "--error-bound"));
      if (n == 0 || !std::isfinite(bound) || bound <= 0.0)
        throw std::invalid_argument("sample count and error bound must be positive and finite");
      if (mode != "ABS" && mode != "REL")
        throw std::invalid_argument("mode must be ABS or REL");
      auto raw = read_bytes(input);
      if (raw.size() != n * sizeof(double))
        throw std::invalid_argument("input length does not match sample count");
      std::vector<double> values(n);
      std::memcpy(values.data(), raw.data(), raw.size());
      SZ3::Config config(n);
      config.openmp = false;
      if (mode == "ABS") {
        config.errorBoundMode = SZ3::EB_ABS;
        config.absErrorBound = bound;
      } else {
        config.errorBoundMode = SZ3::EB_REL;
        config.relErrorBound = bound;
      }
      size_t compressed_size = 0;
      char* compressed = SZ_compress<double>(config, values.data(), compressed_size);
      write_bytes(output, compressed, compressed_size);
      delete[] compressed;
      return 0;
    }
    if (operation == "decode") {
      const auto input = option(argc, argv, "--input");
      const auto output = option(argc, argv, "--output");
      auto compressed = read_bytes(input);
      SZ3::Config config;
      double* values = SZ_decompress<double>(config, compressed.data(), compressed.size());
      write_bytes(output, reinterpret_cast<const char*>(values), config.num * sizeof(double));
      delete[] values;
      return 0;
    }
    throw std::invalid_argument("operation must be encode or decode");
  } catch (const std::exception& e) {
    std::cerr << "sz3_m2b2_helper: " << e.what() << "\n";
    return 2;
  }
}
