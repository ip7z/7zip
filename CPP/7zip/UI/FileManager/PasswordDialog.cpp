// PasswordDialog.cpp

#include "StdAfx.h"

#include "PasswordDialog.h"

#include "../Common/LoadCodecs.h"

#ifdef Z7_LANG
#include "LangUtils.h"
#endif

#ifdef Z7_LANG
static const UInt32 kLangIDs[] =
{
  IDT_PASSWORD_ENTER,
  IDX_PASSWORD_SHOW
};
#endif

void CPasswordDialog::ReadControls()
{
  _passwordEdit.GetText(Password);
  ShowPassword = IsButtonCheckedBool(IDX_PASSWORD_SHOW);
}

void CPasswordDialog::SetTextSpec()
{
  _passwordEdit.SetPasswordChar(ShowPassword ? 0: TEXT('*'));
  _passwordEdit.SetText(Password);
}

bool CPasswordDialog::OnInit()
{
  #ifdef Z7_LANG
  LangSetWindowText(*this, IDD_PASSWORD);
  LangSetDlgItems(*this, kLangIDs, Z7_ARRAY_SIZE(kLangIDs));
  #endif
  _passwordEdit.Attach(GetItem(IDE_PASSWORD_PASSWORD));
  CheckButton(IDX_PASSWORD_SHOW, ShowPassword);
  #ifdef Z7_SHA3_KDF_OPTION
  CheckButton(IDX_PASSWORD_SHA3_KDF, Codecs_GetUseSha3Kdf());
  #else
  ShowItem_Bool(IDX_PASSWORD_SHA3_KDF, false);
  #endif
  SetTextSpec();
  return CModalDialog::OnInit();
}

bool CPasswordDialog::OnButtonClicked(unsigned buttonID, HWND buttonHWND)
{
  if (buttonID == IDX_PASSWORD_SHOW)
  {
    ReadControls();
    SetTextSpec();
    return true;
  }
  return CDialog::OnButtonClicked(buttonID, buttonHWND);
}

void CPasswordDialog::OnOK()
{
  ReadControls();
  #ifdef Z7_SHA3_KDF_OPTION
  /* The 7z KDF is not stored in the archive,
     so the user selects it together with the password. */
  Codecs_SetUseSha3Kdf(IsButtonCheckedBool(IDX_PASSWORD_SHA3_KDF));
  #endif
  CModalDialog::OnOK();
}
