// UserInputUtils.cpp

#include "StdAfx.h"

#include "../../../Common/StdInStream.h"
#include "../../../Common/StringConvert.h"

#include "ConsoleClose.h"
#include "UserInputUtils.h"

static const char kYes = 'y';
static const char kNo = 'n';
static const char kYesAll = 'a';
static const char kNoAll = 's';
static const char kAutoRenameAll = 'u';
static const char kQuit = 'q';

static const char * const kFirstQuestionMessage = "? ";
static const char * const kHelpQuestionMessage =
  "(Y)es / (N)o / (A)lways / (S)kip all / A(u)to rename all / (Q)uit? ";

// return true if pressed Quite;

NUserAnswerMode::EEnum ScanUserYesNoAllQuit(CStdOutStream *outStream)
{
  if (outStream)
    *outStream << kFirstQuestionMessage;
  for (;;)
  {
    if (outStream)
    {
      *outStream << kHelpQuestionMessage;
      outStream->Flush();
    }
    AString scannedString;
    if (!g_StdIn.ScanAStringUntilNewLine(scannedString))
      return NUserAnswerMode::kError;
    if (g_StdIn.Error())
      return NUserAnswerMode::kError;
    scannedString.Trim();
    if (scannedString.IsEmpty() && g_StdIn.Eof())
      return NUserAnswerMode::kEof;

    if (scannedString.Len() == 1)
      switch (::MyCharLower_Ascii(scannedString[0]))
      {
        case kYes:    return NUserAnswerMode::kYes;
        case kNo:     return NUserAnswerMode::kNo;
        case kYesAll: return NUserAnswerMode::kYesAll;
        case kNoAll:  return NUserAnswerMode::kNoAll;
        case kAutoRenameAll: return NUserAnswerMode::kAutoRenameAll;
        case kQuit:   return NUserAnswerMode::kQuit;
        default: break;
      }
  }
}

#ifdef _WIN32
#ifndef UNDER_CE
#define MY_DISABLE_ECHO
#define MY_DISABLE_ECHO_WIN32
#endif
#endif

#ifdef unix
#include <stdio.h>
#include <termios.h>
#include <unistd.h>
#define MY_DISABLE_ECHO
#define MY_DISABLE_ECHO_UNIX
#endif

#if defined(Z7_CONSOLE_PASSWORD_VERIFY) && !defined(_WIN32)
#include <stdio.h>
#include <unistd.h>
#endif

static bool ScanPasswordLine(CStdOutStream *outStream, const char *prompt, UString &psw)
{
  if (outStream)
  {
    *outStream << prompt;
    #ifdef MY_DISABLE_ECHO
    *outStream << " (will not be echoed)";
    #endif
    *outStream << ":";
    outStream->Flush();
  }

  #ifdef MY_DISABLE_ECHO_WIN32
  
  const HANDLE console = GetStdHandle(STD_INPUT_HANDLE);

  /*
  GetStdHandle() returns
    INVALID_HANDLE_VALUE: If the function fails.
    NULL : If an application does not have associated standard handles,
           such as a service running on an interactive desktop,
           and has not redirected them. */
  bool wasChanged = false;
  DWORD mode = 0;
  if (console != INVALID_HANDLE_VALUE && console != NULL)
    if (GetConsoleMode(console, &mode))
      wasChanged = (SetConsoleMode(console, mode & ~(DWORD)ENABLE_ECHO_INPUT) != 0);
  const bool res = g_StdIn.ScanUStringUntilNewLine(psw);
  if (wasChanged)
    SetConsoleMode(console, mode);

  #elif defined(MY_DISABLE_ECHO_UNIX)

  int ifd = fileno(stdin);
  bool wasChanged = false;
  struct termios old_mode = {};
  struct termios new_mode = {};

  if (tcgetattr(ifd, &old_mode) == 0) {
    new_mode = old_mode;
    new_mode.c_lflag &= ~ECHO;

    wasChanged = true;

    tcsetattr(ifd, TCSADRAIN, &new_mode);
  }

  bool res = g_StdIn.ScanUStringUntilNewLine(psw);

  if (wasChanged) {
    tcsetattr(ifd, TCSADRAIN, &old_mode);
  }
    
  #else
  
  const bool res = g_StdIn.ScanUStringUntilNewLine(psw);
  
  #endif

  if (outStream)
  {
    *outStream << endl;
    outStream->Flush();
  }

  return res;
}

#ifdef Z7_CONSOLE_PASSWORD_VERIFY
static bool IsStdInTerminal()
{
  #ifdef _WIN32
    #ifdef UNDER_CE
    return false;
    #else
    const HANDLE console = GetStdHandle(STD_INPUT_HANDLE);
    if (console == INVALID_HANDLE_VALUE || console == NULL)
      return false;
    DWORD mode = 0;
    return GetConsoleMode(console, &mode) != 0;
    #endif
  #else
  return isatty(fileno(stdin)) != 0;
  #endif
}
#endif

static HRESULT GetPassword_Impl(CStdOutStream *outStream, UString &psw, bool verify, CStdOutStream *errStream)
{
  if (NConsoleClose::TestBreakSignal())
    return E_ABORT;

  if (!ScanPasswordLine(outStream, "\nEnter password", psw))
    return E_INVALIDARG;
  if (NConsoleClose::TestBreakSignal())
    return E_ABORT;
  if (g_StdIn.Error())
    return E_FAIL;
  if (g_StdIn.Eof() && psw.IsEmpty())
    return E_ABORT;

  #ifdef Z7_CONSOLE_PASSWORD_VERIFY
  if (verify && IsStdInTerminal())
  {
    if (g_StdIn.Eof())
      return E_ABORT;
    UString_Wipe psw2;
    if (!ScanPasswordLine(outStream, "Verify password", psw2))
      return E_INVALIDARG;
    if (NConsoleClose::TestBreakSignal())
      return E_ABORT;
    if (g_StdIn.Error())
      return E_FAIL;
    if (g_StdIn.Eof() && psw2.IsEmpty())
      return E_ABORT;
    if (psw != psw2)
    {
      CStdOutStream *msgStream = errStream ? errStream : outStream;
      if (msgStream)
      {
        *msgStream << "password verification failed" << endl;
        msgStream->Flush();
      }
      return E_ABORT;
    }
  }
  #else
  UNUSED_VAR(verify)
  UNUSED_VAR(errStream)
  #endif

  return S_OK;
}

HRESULT GetPassword_HRESULT(CStdOutStream *outStream, UString &psw, bool verify, CStdOutStream *errStream)
{
  const HRESULT res = GetPassword_Impl(outStream, psw, verify, errStream);
  if (res != S_OK)
    psw.Wipe_and_Empty();
  return res;
}
