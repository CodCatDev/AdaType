Name:           ada-type
Version:        0.1.0
Release:        1%{?dist}
Summary:        Lightweight IDE for Ada built with GTK4 and Libadwaita
License:        Apache-2.0
URL:            https://github.com/HotdogHF/AdaType
Source0:        AdaType-%{version}.tar.gz
BuildArch:      noarch

BuildRequires:  python3-devel
BuildRequires:  python3-pip
BuildRequires:  python3-wheel
BuildRequires:  python3-setuptools

Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       gtksourceview5
Requires:       vte291-gtk4

%description
A lightweight, modern IDE for the Ada programming language built with GTK4 and Libadwaita.

%prep
%autosetup -n AdaType-%{version}

%build
python3 -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .

%install
python3 -m pip install --no-deps --no-index --root %{buildroot} --prefix %{_prefix} dist/*.whl
if [ -f "org.example.AdaType.desktop" ]; then
    install -Dm644 org.example.AdaType.desktop %{buildroot}%{_datadir}/applications/org.example.AdaType.desktop
fi

%files
%{_bindir}/*
%{python3_sitelib}/*
%{_datadir}/applications/*.desktop
