#include "SiskinPawn.h"
#include "SiskinAutoTest.h"
#include "SiskinTour.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "AssetCompilingManager.h"
#include "Common/UdpSocketBuilder.h"
#include "Components/SkyLightComponent.h"
#include "Engine/SkyLight.h"
#include "EngineUtils.h"
#include "PipelineStateCache.h"
#include "UnrealClient.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Sockets.h"
#include "SocketSubsystem.h"
#include "UObject/ConstructorHelpers.h"

// Keyboard feel. Keys are on or off, so the stick values move at these speeds.
constexpr double StickSpeed = 3;                     // stick range per second, for lean and turn
constexpr double ThrottleSpeed = 0.5;                // height hold off: throttle range per second. The throttle stays where it is left.
constexpr double KeyTurn = 0.35;                     // stick position of a held turn key: 98 deg/s
constexpr double KeyLeanAcro = 0.5;                  // the same for the arrow keys in acro mode: 185 deg/s
constexpr double ClimbSpeed = 5, DescendSpeed = 2;   // m/s, height hold on, W or S held
constexpr double PhoneTimeout = 0.5;                 // s without a phone message: level the drone and hold the height
constexpr double CrashSpeed = 3, Friction = 0.5;     // m/s into the surface; friction is an estimate

static bool OnShore(const UObject* World) { return UGameplayStatics::GetCurrentLevelName(World) == TEXT("Shore"); }

ASiskinPawn::ASiskinPawn()
{
	PrimaryActorTick.bCanEverTick = true;
	AutoPossessPlayer = EAutoReceiveInput::Disabled;
	SpawnCollisionHandlingMethod = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	RootComponent = CreateDefaultSubobject<USceneComponent>("Root");   // the center of gravity

	const auto Part = [this](const TCHAR* Name, const FVector& At)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		const ConstructorHelpers::FObjectFinder<UStaticMesh> Mesh(*FString::Printf(TEXT("/Game/Drone/%s"), Name));
		C->SetStaticMesh(Mesh.Object);
		C->SetupAttachment(RootComponent);
		C->SetRelativeLocation(At);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Meshes.Add(C);
		return C;
	};
	const auto Place = [](const double (&P)[3]) { return ToUnreal(siskin::Vec{P[0], P[1], P[2]}); };
	Part(TEXT("Frame"), FVector::ZeroVector);
	Part(TEXT("Battery"), FVector::ZeroVector);
	CameraMesh = Part(TEXT("Camera"), Place(siskin::data::kCameraPivot));
	for (int32 i = 0; i < 4; ++i)
		Rotors.Add(Part(*FString::Printf(TEXT("Rotor_%d"), i + 1), Place(siskin::data::kPropPos[i])));

	FpvCamera = CreateDefaultSubobject<UCameraComponent>("FpvCamera");
	FpvCamera->SetupAttachment(CameraMesh);
	FpvCamera->SetFieldOfView(110);
	ChaseCamera = CreateDefaultSubobject<UCameraComponent>("ChaseCamera");
	ChaseCamera->SetupAttachment(RootComponent);
	ChaseCamera->SetUsingAbsoluteLocation(true);
	ChaseCamera->SetUsingAbsoluteRotation(true);
	ChaseCamera->SetAutoActivate(false);
}

void ASiskinPawn::BeginPlay()
{
	Super::BeginPlay();
	Body = FBox(ForceInit);
	for (const UStaticMeshComponent* C : Meshes)
		if (C->GetStaticMesh()) Body += C->GetStaticMesh()->GetBoundingBox().TransformBy(C->GetRelativeTransform());
	if (!Body.IsValid) { UE_LOG(LogTemp, Error, TEXT("SISKIN no drone meshes. Run setup_content.py.")); return; }

	CameraMesh->SetRelativeRotation(FRotator(CameraTilt, 0, 0));
	FpvCamera->SetRelativeLocation(FVector(CameraMesh->GetStaticMesh()->GetBoundingBox().Max.X + 0.2, 0, 0));   // in front of the lens
	Start = FTransform(FRotator(0, GetActorRotation().Yaw, 0), GetActorLocation());
	FHitResult Pad;                                                    // stand on the surface below the start point
	const FVector Center = Start.TransformVector(Body.GetCenter()), From = Start.GetLocation() + Center;
	if (GetWorld()->SweepSingleByChannel(Pad, From + FVector(0, 0, 100), From - FVector(0, 0, 1000), Start.GetRotation(), ECC_Pawn,
		FCollisionShape::MakeBox(Body.GetExtent()), FCollisionQueryParams(NAME_None, false, this)))
		Start.SetLocation(Pad.Location - Center + FVector(0, 0, 0.01));
	Restart();
	FParse::Value(FCommandLine::Get(), TEXT("SiskinVideo="), FilmFolder);
	FString Places;
	if (FParse::Value(FCommandLine::Get(), TEXT("SiskinTour="), Places)) Tour = MakeShared<FSiskinTour>(Places);
	else if (FParse::Param(FCommandLine::Get(), TEXT("SiskinAutoTest"))) Test = MakeShared<FSiskinAutoTest>(*this);
	else
	{
		PhoneSocket = FUdpSocketBuilder(TEXT("SiskinPhone")).AsNonBlocking().BoundToAddress(FIPv4Address(127, 0, 0, 1)).BoundToPort(8124).Build();
		if (!PhoneSocket) UE_LOG(LogTemp, Warning, TEXT("SISKIN no phone control: UDP port 8124 is in use."));
	}
}

void ASiskinPawn::EndPlay(const EEndPlayReason::Type Reason)
{
	if (PhoneSocket) ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->DestroySocket(PhoneSocket);
	PhoneSocket = nullptr;
	Super::EndPlay(Reason);
}

// One message: roll pitch throttle yaw, height hold as the phone knows it, the phone's time, key (M, H, C, R or -).
void ASiskinPawn::ReadPhone()
{
	PhoneKey = 0;
	if (!PhoneSocket) return;
	const TSharedRef<FInternetAddr> Sender = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->CreateInternetAddr();
	const double Now = FPlatformTime::Seconds();
	FString Stamp;
	uint8 Data[128];
	int32 Size = 0;
	while (PhoneSocket->RecvFrom(Data, sizeof(Data) - 1, Size, *Sender) && Size > 0)
	{
		Data[Size] = 0;
		TArray<FString> Part;
		FString(ANSI_TO_TCHAR(reinterpret_cast<const char*>(Data))).ParseIntoArrayWS(Part);
		double V[4];
		bool bGood = Part.Num() == 7;
		for (int32 i = 0; bGood && i < 4; ++i) { V[i] = FCString::Atod(*Part[i]); bGood = FMath::IsFinite(V[i]); }
		if (!bGood) continue;
		Phone.roll = FMath::Clamp(V[0], -1.0, 1.0);
		Phone.pitch = FMath::Clamp(V[1], -1.0, 1.0);
		Phone.yaw = FMath::Clamp(V[3], -1.0, 1.0);
		// Right after height hold changes, the phone still sends the throttle for the old setting. Keep ours until it knows.
		if ((Part[4] == TEXT("1")) == bHeightHold) Phone.throttle = FMath::Clamp(V[2], 0.0, 1.0);
		else Phone.throttle = Pilot.throttle;
		if (Part[6] != TEXT("-")) PhoneKey = Part[6][0];
		Stamp = Part[5];
		PhoneHeard = Now;
	}
	if (!Stamp.IsEmpty())
	{
		const siskin::Sticks& S = Drone.sticks;
		const FTCHARToUTF8 Reply(*FString::Printf(TEXT("%d %d %.4f %.4f %.4f %.4f %.3f %s"), bHeightHold ? 1 : 0,
			Drone.mode == siskin::Mode::Acro ? 1 : 0, S.throttle, S.roll, S.pitch, S.yaw, Drone.position.z, *Stamp));
		int32 Sent = 0;
		PhoneSocket->SendTo(reinterpret_cast<const uint8*>(Reply.Get()), Reply.Length(), Sent, *Sender);
	}
	else if (PhoneHeard > 0 && Now - PhoneHeard > PhoneTimeout)
	{
		PhoneHeard = 0;                                                // back to the keyboard
		if (!bTouring) HoldStill();
		UE_LOG(LogTemp, Display, TEXT("SISKIN phone link lost: angle mode, height hold on"));
	}
}

void ASiskinPawn::HoldStill()
{
	Pilot = {0.5, 0, 0, 0};
	Drone.mode = siskin::Mode::Angle;
	bHeightHold = true;
	HoldZ = Drone.position.z;
}

void ASiskinPawn::StartTour()
{
	const FString File = FPaths::ProjectContentDir() / TEXT("Tour/tour-") + UGameplayStatics::GetCurrentLevelName(this) + TEXT(".txt");
	TArray<FString> Lines;
	FFileHelper::LoadFileToStringArray(Lines, *File);
	TourPath.Reset();
	for (const FString& Line : Lines)
	{
		TArray<FString> V;
		if (Line.ParseIntoArrayWS(V) == 3) TourPath.Add({FCString::Atod(*V[0]), FCString::Atod(*V[1]), FCString::Atod(*V[2])});
	}
	if (TourPath.Num() < 4) { UE_LOG(LogTemp, Warning, TEXT("SISKIN no tour path: %s"), *File); return; }
	int32 Near = 0;
	for (int32 i = 1; i < TourPath.Num(); ++i)
		if (siskin::Length(TourPath[i] - Drone.position) < siskin::Length(TourPath[Near] - Drone.position)) Near = i;
	Restart();
	HoldStill();
	bTouring = true;
	TourTime = Near / 10.0;
	TourRate = Speed / 100.0;
	FlyTour(0);
}

// The path gives position, speed and acceleration. The propellers can only push upward from the drone, so gravity, air drag
// and acceleration together give the lean. The nose points along the path.
void ASiskinPawn::FlyTour(double Dt)
{
	TourRate += FMath::Clamp(Speed / 100.0 - TourRate, -0.5 * Dt, 0.5 * Dt);
	TourTime = FMath::Fmod(TourTime + TourRate * Dt, TourPath.Num() / 10.0);
	const int32 i = int32(TourTime * 10);
	const double f = TourTime * 10 - i, g = 1 - f;
	const auto P = [this, i](int32 k) { return TourPath[(i + k + TourPath.Num()) % TourPath.Num()]; };
	const siskin::Vec A = P(-1), B = P(0), C = P(1), D = P(2);         // a smooth curve near the points (cubic B-spline)
	Drone.position = (A * (g * g * g) + B * (3 * f * f * f - 6 * f * f + 4) + C * (3 * g * g * g - 6 * g * g + 4) + D * (f * f * f)) * (1 / 6.0);
	Drone.velocity = ((B - A) * (g * g) + (C - B) * (2 - g * g - f * f) + (D - C) * (f * f)) * (5 * TourRate);
	const siskin::Vec Change = ((A - B * 2 + C) * g + (B - C * 2 + D) * f) * (100 * TourRate * TourRate);
	const double Drag = 0.41 + 0.0126 * siskin::Length(Drone.velocity);  // 1/s: propellers and body, near the values in SiskinFlight.h
	const siskin::Vec Up = Change + Drone.velocity * Drag + siskin::Vec{0, 0, Drone.params.gravity};
	Drone.attitude = ToFlight(FRotationMatrix::MakeFromZX(ToUnreal(Up), ToUnreal(siskin::Vec{Drone.velocity.x, Drone.velocity.y, 0})).ToQuat());
	Drone.rate = {};
	for (siskin::Rotor& R : Drone.rotors) R.speed = 974;               // rad/s, as in hover
}

void ASiskinPawn::Restart()
{
	bTouring = false;
	const siskin::Mode Mode = Drone.mode;
	Drone = siskin::Drone();
	Drone.mode = Mode;
	Drone.position = ToFlight(Start.GetLocation());
	Drone.attitude = ToFlight(Start.GetRotation());
	Pilot = {bHeightHold ? 0.5 : 0.0, 0, 0, 0};
	HoldZ = Drone.position.z;
	HoverThrottle = 0.225;
	bCrashed = false;
	GroundTick = Tick1200;
}

void ASiskinPawn::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Body.IsValid) return;
	Sky();
	if (Tour) { Tour->Frame(*this); return; }
	ReadPhone();
	KeyPresses();
	if (!FilmFolder.IsEmpty()) Film();
	if (bMenu) DeltaSeconds = 0;

	// Controls run at 120 Hz, the flight model at 1200 Hz. Neither depends on the frame rate.
	Pending += FMath::Min(DeltaSeconds, 0.1f) * 1200.0 + 1e-3;
	int32 Left = int32(Pending);
	Pending -= Left + 1e-3;
	while (Left > 0)
	{
		if (bTouring)
		{
			FlyTour(Left / 1200.0);
			Tick1200 += Left;
			break;
		}
		if (Tick1200 % 10 == 0)
		{
			PilotSticks(1.0 / 120);
			Drone.sticks = Pilot;
			if (bHeightHold) Drone.sticks.throttle = HoldHeight(1.0 / 120);
			// Motors stop on the ground at low throttle. Else the controller stores a correction and the next takeoff kicks.
			Drone.armed = !OnGround() || Drone.sticks.throttle > 0.1;
			if (Test) Test->Measure();
		}
		const int32 Steps = FMath::Min(Left, 10 - int32(Tick1200 % 10));
		const FVector From = ToUnreal(Drone.position);
		Drone.Advance(Steps / 1200.0);
		Tick1200 += Steps;
		Left -= Steps;
		Contact(From, Steps / 1200.0);
	}

	SetActorLocationAndRotation(ToUnreal(Drone.position), ToUnreal(Drone.attitude));
	for (int32 i = 0; i < 4; ++i)
	{
		// Real speed is about 900 deg per frame, which looks like flicker. Show at most 40 deg per frame.
		// Counterclockwise from above is a negative yaw in Unreal.
		const double Turn = FMath::Min(FMath::RadiansToDegrees(Drone.rotors[i].speed * DeltaSeconds), 40.0);
		Rotors[i]->AddRelativeRotation(FRotator(0, -siskin::data::kSpin[i] * Turn, 0));
	}
	const FVector Offset = FRotator(0, GetActorRotation().Yaw, 0).RotateVector(ChaseOffset);
	ChaseCamera->SetWorldLocationAndRotation(GetActorLocation() + Offset, (-Offset).Rotation());
	if (Test) Test->Frame();
}

// The sky light makes its light from a picture of the sky. Unreal takes it when the map opens. In the Windows download, the
// sky ball is not visible yet at that time, and all shade stays black. So take the picture again until 5 s after the last wait.
void ASiskinPawn::Sky()
{
	const double Now = GetWorld()->GetTimeSeconds();
	bLoading = PipelineStateCache::NumActivePrecacheRequests() > 0;
	if (bLoading) SkyEnd = Now + 5;
	if (Now < SkyNext || SkyNext > SkyEnd) return;
	SkyNext = Now + 1;
	for (TActorIterator<ASkyLight> Light(GetWorld()); Light; ++Light) Light->GetLightComponent()->RecaptureSky();
}

// The menu, then the tour: one picture for each frame. Use it with -benchmark -fps=30.
void ASiskinPawn::Film()
{
	const double Now = FilmFrame / 30.0;
	const auto At = [this](double Second) { return FilmFrame == FMath::RoundToInt32(Second * 30); };
	if (FilmFrame == -240) FAssetCompilingManager::Get().FinishAllCompilation();
	if (At(0)) SetScreen(true, false);
	if (At(1.2) || At(1.5)) ++MenuRow;                                 // to the row of the tour
	if (At(2.3)) { StartTour(); SetScreen(false, false); }
	if (At(17) || At(29) || At(43)) { FpvCamera->SetActive(ChaseCamera->IsActive()); ChaseCamera->SetActive(!ChaseCamera->IsActive()); }
	if (Now > 55) UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
	else if (FilmFrame >= 0) FScreenshotRequest::RequestScreenshot(FilmFolder / FString::Printf(TEXT("%05d.png"), FilmFrame), true, false);
	++FilmFrame;
}

void ASiskinPawn::KeyPresses()
{
	APlayerController* Keys = GetController<APlayerController>();
	if (!Keys) return;
	const auto Pressed = [this, Keys](const FKey& Key, TCHAR Letter) { return Keys->WasInputKeyJustPressed(Key) || PhoneKey == Letter; };
	if (Keys->WasInputKeyJustPressed(EKeys::Escape)) SetScreen(!bMenu && !bOutside, bMenu);
	else if (bOutside && Keys->WasInputKeyJustPressed(EKeys::LeftMouseButton)) SetScreen(false, false);
	const int32 Row = bMenu ? ChosenRow() : -1;
	const auto Down = [Keys](std::initializer_list<FKey> Any) { for (const FKey& K : Any) if (Keys->WasInputKeyJustPressed(K)) return true; return false; };
	const bool bSpeedRow = bMenu && MenuRow == RowSpeed;
	Speed += 25 * (int32(Down({EKeys::Equals, EKeys::Add}) || (bSpeedRow && Down({EKeys::Right}))) - int32(Down({EKeys::Hyphen, EKeys::Subtract}) || (bSpeedRow && Down({EKeys::Left}))));
	Speed = Row == RowSpeed ? (Speed >= 200 ? 25 : Speed + 25) : FMath::Clamp(Speed, 25, 200);
	const bool bTourKey = Keys->WasInputKeyJustPressed(EKeys::T) || Row == RowTour;
	const bool bPhoneStick = PhoneHeard > 0 && FMath::Max3(FMath::Abs(Phone.roll), FMath::Abs(Phone.pitch), FMath::Abs(Phone.yaw)) > 0.3;
	if (bTouring && (bTourKey || bPhoneStick || (!bMenu && Down({EKeys::W, EKeys::S, EKeys::A, EKeys::D, EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right}))))
	{
		bTouring = false;                                              // the pilot has control, at the present speed
		HoldStill();
	}
	else if (bTourKey) StartTour();
	if (Row == RowTour) SetScreen(false, false);
	if (Pressed(EKeys::M, 'M') || Row == RowMode) Drone.mode = Drone.mode == siskin::Mode::Angle ? siskin::Mode::Acro : siskin::Mode::Angle;
	if (Pressed(EKeys::H, 'H') || Row == RowHold)
	{
		bHeightHold = !bHeightHold;
		HoldZ = Drone.position.z;
		Pilot.throttle = bHeightHold ? 0.5 : Drone.sticks.throttle;    // no jump
		Phone.throttle = Pilot.throttle;
	}
	if (Pressed(EKeys::C, 'C') || Row == RowCamera)
	{
		const bool bChase = !ChaseCamera->IsActive();
		ChaseCamera->SetActive(bChase);
		FpvCamera->SetActive(!bChase);
	}
	if (Pressed(EKeys::R, 'R') || Row == RowRestart) { Restart(); if (bMenu) SetScreen(false, false); }
	if (Row == RowContinue || Row == RowMap) SetScreen(false, false);
	if (Row == RowMap) UGameplayStatics::OpenLevel(this, OnShore(this) ? TEXT("/Game/Field") : TEXT("/Game/Shore"));
	if (Row == RowQuit) UKismetSystemLibrary::QuitGame(this, Keys, EQuitPreference::Quit, false);
}

void ASiskinPawn::SetScreen(bool bOpenMenu, bool bFree)
{
	APlayerController* Keys = GetController<APlayerController>();
	bMenu = bOpenMenu;
	bOutside = bFree;
	MenuRow = 0;
	Keys->GetMousePosition(MenuMouse.X, MenuMouse.Y);
	if (bMenu || bOutside) Keys->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false));
	else Keys->SetInputMode(FInputModeGameOnly());
	Keys->SetShowMouseCursor(bMenu || bOutside);
}

int32 ASiskinPawn::ChosenRow()
{
	const APlayerController* Keys = GetController<APlayerController>();
	const int32 Step = int32(Keys->WasInputKeyJustPressed(EKeys::Down)) - int32(Keys->WasInputKeyJustPressed(EKeys::Up));
	MenuRow = (MenuRow + Step + MenuRows) % MenuRows;
	if (Keys->WasInputKeyJustPressed(EKeys::Enter)) return MenuRow;

	FVector2D Mouse;
	int32 X, Y;
	if (!Keys->GetMousePosition(Mouse.X, Mouse.Y)) return -1;
	Keys->GetViewportSize(X, Y);
	const bool bClick = Keys->WasInputKeyJustPressed(EKeys::LeftMouseButton), bMoved = Mouse != MenuMouse;
	MenuMouse = Mouse;
	for (int32 i = 0; i < MenuRows; ++i)
		if (MenuBox(i, FVector2D(X, Y)).IsInside(Mouse))
		{
			if (bMoved || bClick) MenuRow = i;                         // a mouse at rest does not disturb the arrow keys
			if (bClick) return i;
		}
	return -1;
}

TPair<FString, FString> ASiskinPawn::MenuText(int32 Row) const
{
	switch (Row)
	{
	case RowContinue: return {TEXT("Continue"), TEXT("")};
	case RowRestart: return {TEXT("Back to the start"), TEXT("")};
	case RowTour: return {TEXT("Automatic tour"), bTouring ? TEXT("On") : TEXT("Off")};
	case RowSpeed: return {TEXT("Speed"), FString::Printf(TEXT("%d %%"), Speed)};
	case RowCamera: return {TEXT("Camera"), ChaseCamera->IsActive() ? TEXT("Behind the drone") : TEXT("On the drone")};
	case RowMode: return {TEXT("Flight mode"), Drone.mode == siskin::Mode::Angle ? TEXT("Angle (easy)") : TEXT("Acro (difficult)")};
	case RowHold: return {TEXT("Height hold"), bHeightHold ? TEXT("On") : TEXT("Off")};
	case RowMap: return {TEXT("Map"), OnShore(this) ? TEXT("Lake and forest") : TEXT("Test field")};
	default: return {TEXT("Quit the game"), TEXT("")};
	}
}

static double MenuScale(const FVector2D& Screen) { return FMath::Min(Screen.X / 1280, Screen.Y / 720); }

FBox2D ASiskinPawn::MenuBox(int32 Row, const FVector2D& Screen)
{
	const FVector2D At = Screen / 2 + FVector2D(-430, -168 + 40 * Row) * MenuScale(Screen);
	return FBox2D(At, At + FVector2D(460, 35) * MenuScale(Screen));
}

// Phone or keyboard to the four stick values in Pilot. A connected phone replaces the keyboard sticks.
void ASiskinPawn::PilotSticks(double Dt)
{
	if (PhoneHeard > 0) { Pilot = Phone; return; }
	const APlayerController* Keys = GetController<APlayerController>();
	if (!Keys) return;
	const auto Pair = [Keys](const FKey& Plus, const FKey& Minus) { return double(Keys->IsInputKeyDown(Plus)) - double(Keys->IsInputKeyDown(Minus)); };
	const auto Move = [](double& Value, double Goal, double Step) { Value += FMath::Clamp(Goal - Value, -Step, Step); };
	const double Lean = Drone.mode == siskin::Mode::Acro ? KeyLeanAcro : FMath::Min(Speed / 100.0, 1.0);
	Move(Pilot.roll, Lean * Pair(EKeys::Right, EKeys::Left), StickSpeed * Dt);
	Move(Pilot.pitch, Lean * Pair(EKeys::Up, EKeys::Down), StickSpeed * Dt);
	Move(Pilot.yaw, KeyTurn * Pair(EKeys::D, EKeys::A), StickSpeed * Dt);
	const double Climb = Pair(EKeys::W, EKeys::S);
	if (bHeightHold) Move(Pilot.throttle, 0.5 + 0.5 * Climb, StickSpeed / 2 * Dt);
	else Pilot.throttle = FMath::Clamp(Pilot.throttle + Climb * ThrottleSpeed * Dt, 0.0, 1.0);
}

double ASiskinPawn::HoldHeight(double Dt)
{
	const double Stick = 2 * Pilot.throttle - 1, Climb = Stick * (Stick > 0 ? ClimbSpeed : DescendSpeed), Z = Drone.position.z;
	if (OnGround() && Climb <= 0) { HoldZ = Z; return 0; }             // rest until the pilot climbs
	if (Climb != 0) HoldZ = Z + 0.3 * Drone.velocity.z;                // hold where the drone can stop, 0.3 s ahead
	const double Error = (Climb != 0 ? Climb : 2 * (HoldZ - Z)) - Drone.velocity.z;
	HoverThrottle = FMath::Clamp(HoverThrottle + 0.1 * Error * Dt, 0.1, 0.5);
	const double Up = siskin::Rotate(Drone.attitude, {0, 0, 1}).z;     // a leaning drone needs more throttle
	return Up > 0 ? FMath::Clamp((HoverThrottle + 0.06 * Error) / FMath::Pow(FMath::Max(Up, 0.3), 0.7), 0.0, 1.0) : 0;
}

// The flight model does not know the world. Move a box along the last bit of flight. On a hit: stop the speed into the
// surface, slide with friction, and on the ground turn the drone flat. No bounce, and a hit does not start a spin.
void ASiskinPawn::Contact(const FVector& From, double Dt)
{
	FQuat Turn = ToUnreal(Drone.attitude);
	const FVector Center = Turn.RotateVector(Body.GetCenter());
	const FCollisionShape Box = FCollisionShape::MakeBox(Body.GetExtent());
	const FCollisionQueryParams Ignore(NAME_None, false, this);
	FVector At = From + Center, Way = ToUnreal(Drone.position) - From, V = ToUnreal(Drone.velocity);
	bool bHit = false;
	for (int32 i = 0; i < 4; ++i)
	{
		FHitResult Hit;
		if (!GetWorld()->SweepSingleByChannel(Hit, At, At + Way, Turn, ECC_Pawn, Box, Ignore)) { At += Way; break; }
		bHit = true;
		const FVector N = Hit.Normal;
		if (Hit.bStartPenetrating) At += N * (Hit.PenetrationDepth + 0.01);
		else { At = Hit.Location + N * 0.01; Way *= 1 - Hit.Time; }
		Way -= N * FMath::Min(0.0, Way | N);
		if (N.Z > 0.7) { GroundTick = Tick1200; GroundNormal = N; }

		const double Into = -(V | N);
		if (Into <= 0) continue;
		if (Into > CrashSpeed * 100)
		{
			bCrashed = true;
			UE_LOG(LogTemp, Display, TEXT("SISKIN CRASH %.1f m/s into %s"), Into / 100, *GetNameSafe(Hit.GetActor()));
		}
		V += N * Into;                                                 // V now runs along the surface
		V -= V.GetSafeNormal() * FMath::Min(V.Size(), Friction * Into);
	}
	if (OnGround())
	{
		const FVector Up = Turn.GetUpVector();
		const FQuat Flat = FQuat::FindBetweenNormals(Up, (Up | GroundNormal) < 0 ? -GroundNormal : GroundNormal);
		Turn = FQuat::Slerp(FQuat::Identity, Flat, 1 - FMath::Exp(-10 * Dt)) * Turn;
		Drone.attitude = ToFlight(Turn.GetNormalized());
		Drone.rate = Drone.rate * FMath::Exp(-20 * Dt);
	}
	if (bHit)
	{
		Drone.position = ToFlight(At - Center);
		Drone.velocity = ToFlight(V);
	}
}

void ASiskinHUD::DrawHUD()
{
	Super::DrawHUD();
	const ASiskinPawn* Pawn = Cast<ASiskinPawn>(GetOwningPawn());
	if (!Pawn || Pawn->Tour) return;
	const siskin::Drone& D = Pawn->Drone;
	FString Line = FString::Printf(TEXT("%3.0f km/h   %.1f m   %.1f V   "), siskin::Length(D.velocity) * 3.6, D.position.z, D.volts);
	if (Pawn->bTouring) Line += TEXT("TOUR");
	else Line += FString(D.mode == siskin::Mode::Angle ? TEXT("ANGLE") : TEXT("ACRO")) + (Pawn->bHeightHold ? TEXT("   HEIGHT HOLD") : TEXT(""));
	if (Pawn->bTouring || Pawn->Speed != 100) Line += FString::Printf(TEXT("   SPEED %d %%"), Pawn->Speed);
	float Wide, High;
	GetTextSize(Line, Wide, High, GEngine->GetLargeFont(), 1.5f);
	DrawRect(FLinearColor(0, 0, 0, 0.45f), 20, 24, FMath::Max(460.f, Wide + 20), 36);
	DrawText(Line, FLinearColor::White, 30, 30, GEngine->GetLargeFont(), 1.5f);

	const FVector2D Screen(Canvas->SizeX, Canvas->SizeY), Middle = Screen / 2;
	if (!Pawn->bMenu)
	{
		const TCHAR* Hint = Pawn->bOutside ? TEXT("Mouse is free. Click here to fly") : Pawn->bLoading ? TEXT("Picture still loads.   Esc: menu") : TEXT("Esc: menu");
		GetTextSize(Hint, Wide, High, GEngine->GetLargeFont(), 1.5f);
		DrawRect(FLinearColor(0, 0, 0, 0.45f), Screen.X - Wide - 40, 24, Wide + 20, 36);
		DrawText(Hint, FLinearColor::White, Screen.X - Wide - 30, 30, GEngine->GetLargeFont(), 1.5f);
		return;
	}

	const float S = MenuScale(Screen);
	const FLinearColor Yellow = FColor(0xe9, 0xb9, 0x2a), Dark = FColor(0x17, 0x22, 0x2d), Light = FColor(0xee, 0xf3, 0xf5), Dim = FColor(0xa9, 0xb8, 0xc4);
	const auto Write = [&](const FString& Text, const FLinearColor& Color, const FVector2D& At, float Size)
	{
		DrawText(Text, Color, At.X, At.Y, GEngine->GetLargeFont(), Size * S);
	};
	DrawRect(Dark.CopyWithNewOpacity(0.85f), Middle.X - 460 * S, Middle.Y - 235 * S, 920 * S, 470 * S);
	Write(TEXT("Siskin 5"), Yellow, Middle + FVector2D(-416, -212) * S, 2.4f);
	for (int32 i = 0; i < ASiskinPawn::MenuRows; ++i)
	{
		const FBox2D Box = ASiskinPawn::MenuBox(i, Screen);
		const bool bMarked = i == Pawn->MenuRow;
		const TPair<FString, FString> Text = Pawn->MenuText(i);
		DrawRect(bMarked ? Yellow : FLinearColor(1, 1, 1, 0.06f), Box.Min.X, Box.Min.Y, Box.GetSize().X, Box.GetSize().Y);
		Write(Text.Key, bMarked ? Dark : Light, Box.Min + FVector2D(14, 6) * S, 1.5f);
		Write(Text.Value, bMarked ? Dark : Yellow, Box.Min + FVector2D(230, 6) * S, 1.5f);
	}
	const TCHAR* Help[][2] = {{TEXT("W / S"), TEXT("Climb / descend")}, {TEXT("A / D"), TEXT("Turn left / right")}, {TEXT("Arrows"), TEXT("Lean and fly")},
		{TEXT("T"), TEXT("Automatic tour on / off")}, {TEXT("+ / -"), TEXT("Faster / slower")}, {TEXT("C"), TEXT("Camera")}, {TEXT("M"), TEXT("Flight mode")}, {TEXT("H"), TEXT("Height hold")}, {TEXT("R"), TEXT("Back to the start")}, {TEXT("Esc"), TEXT("Menu")}};
	for (int32 i = 0; i < UE_ARRAY_COUNT(Help); ++i)
	{
		Write(Help[i][0], Yellow, Middle + FVector2D(75, -162 + 36 * i) * S, 1.5f);
		Write(Help[i][1], Light, Middle + FVector2D(175, -162 + 36 * i) * S, 1.5f);
	}
	Write(TEXT("Select: mouse, or arrow keys and Enter. In the tour, press W, S, A, D or an arrow key to fly yourself."), Dim, Middle + FVector2D(-416, 190) * S, 1.2f);
	Write(TEXT("Esc again: no menu, and the mouse is free for other windows. The game goes on."), Dim, Middle + FVector2D(-416, 211) * S, 1.2f);
}
