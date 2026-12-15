#pragma once
#include <string>

// The first n characters of a UTF-8 string. ESPHome's text max_length
// counts bytes, and letters like Æ Ø Å Ä Ö take two bytes each, so the
// silkscreen texts are limited to 12 characters here instead.
inline std::string utf8_first(const std::string &s, size_t n) {
  size_t chars = 0, i = 0;
  for (; i < s.size(); i++) {
    if ((static_cast<unsigned char>(s[i]) & 0xC0) != 0x80) {  // first byte of a character
      if (chars == n) break;
      chars++;
    }
  }
  return s.substr(0, i);
}
