#include "SiskinAutoTest.h"
#include "SiskinPawn.h"
#include "AssetCompilingManager.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "InputKeyEventArgs.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "UnrealClient.h"

constexpr double Rpm = 9.549297;

FSiskinAutoTest::FSiskinAutoTest(ASiskinPawn& P) : Pawn(P)
{
	FParse::Value(FCommandLine::Get(), TEXT("SiskinShots="), Shots);
	StartWall = FPlatformTime::Seconds();
}

void FSiskinAutoTest::Check(const TCHAR* What, double Got, double Low, double High)
{
	const bool bOk = Got >= Low && Got <= High;        // NaN fails
	Failures += !bOk;
	UE_LOG(LogTemp, Display, TEXT("SISKIN %s %-52s %10.4f   want %g to %g"), bOk ? TEXT("ok  ") : TEXT("FAIL"), What, Got, Low, High);
}

void FSiskinAutoTest::Shot(const TCHAR* Name, double From)
{
	if (Shots.IsEmpty() || !FApp::CanEverRender() || Seconds < From || Taken.Contains(Name)) return;
	Taken.Add(Name);
	FScreenshotRequest::RequestScreenshot(Shots / Name, true, false);
}

double FSiskinAutoTest::Lean() const
{
	return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(siskin::Rotate(Pawn.Drone.attitude, {0, 0, 1}).z, -1.0, 1.0)));
}

void FSiskinAutoTest::Measure()
{
	const siskin::Drone& D = Pawn.Drone;
	if (bNewStage) { PeakLean = Throttle = Front = Rear = 0; LowZ = 1e9; HighZ = -1e9; Count = 0; bNewStage = false; }
	PeakLean = FMath::Max(PeakLean, Lean());
	LowZ = FMath::Min(LowZ, D.position.z);
	HighZ = FMath::Max(HighZ, D.position.z);
	Throttle += D.sticks.throttle;
	Rear += (D.rotors[0].speed + D.rotors[2].speed) / 2 * Rpm;
	Front += (D.rotors[1].speed + D.rotors[3].speed) / 2 * Rpm;
	++Count;
	if (!Pawn.OnGround()) LastVz = D.velocity.z;
}

void FSiskinAutoTest::Frame()
{
	++Frames;
	for (int32 i = 0; i < 4; ++i)                      // direction of one blade, seen from the drone
	{
		const FVector Now = Pawn.Rotors[i]->GetRelativeTransform().TransformVector(FVector::ForwardVector);
		if (StageNumber == 3 && !bSpinChecked)
		{
			// Seen from above, X is up on the page and Y is to the right. So a turn from X to Y is clockwise.
			const double Turn = FMath::RadiansToDegrees(FMath::Atan2(Blade[i].X * Now.Y - Blade[i].Y * Now.X, Blade[i] | Now));
			const bool bClockwise = i == 0 || i == 3;
			Check(*FString::Printf(TEXT("motor %d mesh, deg in one frame, + = clockwise"), i + 1), Turn, bClockwise ? 1 : -41, bClockwise ? 41 : -1);
		}
		Blade[i] = Now;
	}
	bSpinChecked = StageNumber >= 3;

	// Decide 30 times per second of flight, so that 30, 60 and 120 frames per second get the same keys at the same time.
	if (Pawn.bMenu) Menu();
	else if (Pawn.Tick1200 / 40 != Decision)
	{
		Decision = Pawn.Tick1200 / 40;
		Seconds = (Pawn.Tick1200 - StageTick) / 1200.0;
		if (Stage())
		{
			++StageNumber;
			StageTick = Pawn.Tick1200;
			bNewStage = true;
			At = Pawn.GetActorLocation();
			TourAt = Pawn.TourTime;
			Heading = Pawn.GetActorRotation();
		}
		else if (Seconds > 20) { Check(TEXT("stage took too long, number"), StageNumber, -1, -1); FPlatformMisc::RequestExitWithStatus(false, 1); }
	}

	APlayerController* Player = Pawn.GetController<APlayerController>();
	for (const FKey& K : {EKeys::W, EKeys::S, EKeys::A, EKeys::D, EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right, EKeys::M, EKeys::H, EKeys::C, EKeys::R, EKeys::Escape, EKeys::Enter, EKeys::T, EKeys::Equals})
		if (Player->IsInputKeyDown(K) != Keys.Contains(K))
			Player->InputKey(FInputKeyEventArgs::CreateSimulated(K, Keys.Contains(K) ? IE_Pressed : IE_Released, Keys.Contains(K) ? 1.f : 0.f));
}

void FSiskinAutoTest::Menu()
{
	static const FKey Script[] = {EKeys::Down, EKeys::Down, EKeys::Down, EKeys::Down, EKeys::Enter, EKeys::Down, EKeys::Enter, EKeys::Down, EKeys::Enter,   // camera, mode, height hold
		EKeys::Enter, EKeys::Up, EKeys::Enter, EKeys::Up, EKeys::Enter, EKeys::Escape};                                       // and back
	if (MenuFrame == 0) MenuTick = Pawn.Tick1200;
	if (MenuFrame == 36)
	{
		Check(TEXT("menu: camera behind the drone"), Pawn.ChaseCamera->IsActive(), 1, 1);
		Check(TEXT("menu: acro mode"), Pawn.Drone.mode == siskin::Mode::Acro, 1, 1);
		Check(TEXT("menu: height hold is off"), Pawn.bHeightHold, 0, 0);
		Check(TEXT("menu: flight time that passed (steps)"), Pawn.Tick1200 - MenuTick, 0, 0);
		Shot(TEXT("menu.png"), 0);
	}
	if (MenuFrame > 100) { Check(TEXT("menu: does not close"), 1, 0, 0); FPlatformMisc::RequestExitWithStatus(false, 1); }
	const int32 Step = MenuFrame / 4;
	Keys = MenuFrame++ % 4 < 2 && Step < UE_ARRAY_COUNT(Script) ? TArray<FKey>{Script[Step]} : TArray<FKey>{};
}

bool FSiskinAutoTest::Stage()
{
	siskin::Drone& D = Pawn.Drone;
	const FVector Forward = Pawn.GetActorForwardVector(), Right = Pawn.GetActorRightVector(), Moved = Pawn.GetActorLocation() - At;
	const FVector Speed = ToUnreal(D.velocity) / 100;
	const auto Tap = [this](const FKey& K, double Until) { Keys = Seconds < Until ? TArray<FKey>{K} : TArray<FKey>{}; };

	switch (StageNumber)
	{
	case 0:                                            // rest on the pad
		if (!Shots.IsEmpty()) FAssetCompilingManager::Get().FinishAllCompilation();
		if (Seconds < 1) return false;
		Check(TEXT("rest: lowest point of the drone above the pad (cm)"), Pawn.GetActorLocation().Z + Pawn.Body.Min.Z - 2, -0.1, 0.1);
		Check(TEXT("rest: speed (m/s)"), Speed.Size(), 0, 0.1);
		return true;

	case 1:                                            // take off
		Keys = {EKeys::W};
		if (Moved.Z < 12) return false;                // cm above the rest position, so that the test also runs on other maps
		Keys = {};
		Check(TEXT("first takeoff: peak lean (deg)"), PeakLean, 0, 3);
		return true;

	case 2:                                            // let the height settle
		return Seconds > 4;

	case 3:                                            // hold height
		Shot(TEXT("hover_fpv.png"), 0);
		if (Seconds < 3) return false;
		Check(TEXT("hover: height (m)"), D.position.z, 0.5, 1.7);
		Check(TEXT("hover: height range in 3 s (m)"), HighZ - LowZ, 0, 0.03);
		Check(TEXT("hover: throttle (%), standalone 22.5"), 100 * Throttle / Count, 22, 23);
		Check(TEXT("hover: front rotors (rpm), standalone 9068"), Front / Count, 9040, 9096);
		Check(TEXT("hover: rear rotors (rpm), standalone 9536"), Rear / Count, 9507, 9565);
		return true;

	case 4:                                            // chase view, then a picture of the model as in assets/check-rear.png
		Tap(EKeys::C, 0.1);
		if (Seconds < 0.3) return false;
		if (!bChaseChecked) { bChaseChecked = true; Check(TEXT("key C: chase camera is on"), Pawn.ChaseCamera->IsActive(), 1, 1); }
		Shot(TEXT("hover_chase.png"), 0.3);
		if (Seconds > 0.6) { Pawn.ChaseOffset = FVector(-38, 28, 20); Pawn.ChaseCamera->SetFieldOfView(40); }
		Shot(TEXT("model_rear.png"), 1.2);
		if (Seconds < 1.5) return false;
		Pawn.ChaseOffset = FVector(-80, 0, 30);
		Pawn.ChaseCamera->SetFieldOfView(90);
		return true;

	case 5:                                            // full lean forward, through gate 1
		Keys = {EKeys::Up};
		Shot(TEXT("forward_chase.png"), 0.9);
		if (Seconds > 1 && Seconds < 1.1) Keys.Add(EKeys::C);
		Shot(TEXT("forward_fpv.png"), 1.3);
		if (Seconds < 2) return false;
		Check(TEXT("forward: peak lean (deg), limit 60"), PeakLean, 59, 61.5);
		Check(TEXT("forward: nose is down (Unreal forward Z)"), Forward.Z, -0.9, -0.8);
		Check(TEXT("forward: Unreal X gained (m)"), Moved.X / 100, 10, 60);
		Check(TEXT("forward: side movement (m)"), Moved.Y / 100, -0.05, 0.05);
		Check(TEXT("forward: height range (m)"), HighZ - LowZ, 0, 0.6);
		UE_LOG(LogTemp, Display, TEXT("SISKIN      forward: %.1f km/h after 2 s"), Speed.X * 3.6);
		return true;

	case 6:                                            // brake
		Keys = {EKeys::Down};
		if (Speed.X > 3) return false;
		Keys = {};
		return true;

	case 7: return Seconds > 3;

	case 8:                                            // mirror check: right is +Y
		Keys = {EKeys::Right};
		if (Seconds < 0.4) return false;
		Check(TEXT("roll right: right side goes down (Unreal right Z)"), Right.Z, -1, -0.1);
		Check(TEXT("roll right: Unreal Y speed (m/s)"), Speed.Y, 0.3, 20);
		return true;

	case 9:
		Keys = {EKeys::Left};
		if (Speed.Y > 1) return false;
		Check(TEXT("roll right: Unreal Y gained (m)"), Moved.Y / 100, 0.1, 20);
		Keys = {};
		return true;

	case 10: return Seconds > 2;

	case 11:                                           // mirror check: a right turn is a larger yaw
		Tap(EKeys::D, 0.8);
		if (Seconds < 1.5) return false;
		Check(TEXT("turn right: Unreal yaw gained (deg)"), FRotator::NormalizeAxis(Pawn.GetActorRotation().Yaw - Heading.Yaw), 30, 120);
		Check(TEXT("no crash so far"), Pawn.bCrashed, 0, 0);
		return true;

	case 12:                                           // land
		Keys = {EKeys::S};
		if (!Pawn.OnGround()) return false;
		Keys = {};
		Check(TEXT("landing: speed at contact (m/s)"), -LastVz, 0.5, 2.5);
		Check(TEXT("landing: is not a crash"), Pawn.bCrashed, 0, 0);
		return true;

	case 13:                                           // rest 3 s, armed
		if (Seconds < 3) return false;
		Check(TEXT("rest 3 s: lean (deg)"), Lean(), 0, 0.1);
		Check(TEXT("rest 3 s: speed (m/s)"), Speed.Size(), 0, 0.1);
		UE_LOG(LogTemp, Display, TEXT("SISKIN END %.6f %.6f %.6f cm, yaw %.5f, %.3f s of flight"),
			Pawn.GetActorLocation().X, Pawn.GetActorLocation().Y, Pawn.GetActorLocation().Z, Pawn.GetActorRotation().Yaw, Pawn.Tick1200 / 1200.0);
		return true;

	case 14:                                           // second takeoff
		Tap(EKeys::W, 0.5);
		if (Seconds < 2) return false;
		Check(TEXT("second takeoff: height (m)"), D.position.z, 0.5, 5);
		Check(TEXT("second takeoff: peak lean (deg)"), PeakLean, 0, 3);
		return true;

	case 15:                                           // height hold off, throttle down: fall
		if (Seconds < 0.1) { Keys = {EKeys::H}; return false; }
		Keys = {EKeys::S};
		if (!Pawn.OnGround()) return false;
		Check(TEXT("key H: height hold is off"), Pawn.bHeightHold, 0, 0);
		Check(TEXT("fall: speed at contact (m/s)"), -LastVz, 3, 12);
		Check(TEXT("fall: is a crash"), Pawn.bCrashed, 1, 1);
		return true;

	case 16:                                           // rest with keys held: the controller must not store a kick
		if (Seconds < 0.1) { Keys = {EKeys::H}; return false; }
		Keys = Seconds < 2.5 ? TArray<FKey>{EKeys::Up, EKeys::Right} : TArray<FKey>{};
		return Seconds > 3;

	case 17:
		Tap(EKeys::W, 0.5);
		if (Seconds < 2) return false;
		Check(TEXT("takeoff after 2.5 s of held arrow keys: height (m)"), D.position.z, 0.5, 5);
		Check(TEXT("takeoff after 2.5 s of held arrow keys: lean (deg)"), PeakLean, 0, 3);
		return true;

	case 18:                                           // acro and back
		Tap(EKeys::M, 0.1);
		if (Seconds < 0.3) return false;
		Check(TEXT("key M: acro mode"), D.mode == siskin::Mode::Acro, 1, 1);
		return true;

	case 19:
		Tap(EKeys::M, 0.1);
		if (Seconds < 0.3) return false;
		Check(TEXT("key M again: angle mode"), D.mode == siskin::Mode::Angle, 1, 1);
		return true;

	case 20:                                           // restart
		Tap(EKeys::R, 0.1);
		if (Seconds < 1) return false;
		Check(TEXT("key R: distance from the start (cm)"), FVector::Dist2D(Pawn.GetActorLocation(), Pawn.Start.GetLocation()), 0, 0.5);
		Check(TEXT("key R: crash flag is clear"), Pawn.bCrashed, 0, 0);
		return true;

	case 21:                                           // menu: open, change three settings and back, close
		if (Seconds < 0.5) { Tap(EKeys::Escape, 0.1); return false; }
		if (Seconds < 0.6)                             // the Esc that closed the menu left the mouse free. One more: back in the game
		{
			if (Keys.IsEmpty()) Check(TEXT("menu: Esc closes it and frees the mouse"), Pawn.bOutside && Pawn.GetController<APlayerController>()->ShouldShowMouseCursor(), 1, 1);
			Keys = {EKeys::Escape};
			return false;
		}
		Keys = {};
		if (Seconds < 0.8) return false;
		Check(TEXT("Esc again: back in the game"), !Pawn.bOutside && !Pawn.bMenu && !Pawn.GetController<APlayerController>()->ShouldShowMouseCursor(), 1, 1);
		Check(TEXT("menu: frames open"), MenuFrame, 53, 63);
		Check(TEXT("menu: camera, mode and height hold are as before"), Pawn.FpvCamera->IsActive() && D.mode == siskin::Mode::Angle && Pawn.bHeightHold, 1, 1);
		return true;

	case 22:                                           // tour: the full path is free, and its end joins its start
	{
		if (Seconds < 0.1) { Keys = {EKeys::T}; return false; }
		Keys = {};
		if (!Pawn.bTouring) { Check(TEXT("key T: tour is on"), 0, 1, 1); return true; }
		const siskin::Drone Was = D;
		const double Time = Pawn.TourTime, Lap = Pawn.TourPath.Num() / 10.0;
		int32 Hits = 0;
		double Step = 0, Jerk = 0, Low = 1e9, MaxLean = 0;
		FCollisionQueryParams Ignore(NAME_None, false, &Pawn);
		Pawn.TourTime = 0;
		Pawn.FlyTour(0);
		for (int32 i = 0; i < Lap * 30 + 3; ++i)
		{
			const siskin::Drone Old = D;
			Pawn.FlyTour(1 / 30.0);
			const FQuat Turn = ToUnreal(D.attitude);
			const FVector Center = Turn.RotateVector(Pawn.Body.GetCenter());
			FHitResult Hit;
			if (Pawn.GetWorld()->SweepSingleByChannel(Hit, ToUnreal(Old.position) + Center, ToUnreal(D.position) + Center, Turn, ECC_Pawn, FCollisionShape::MakeBox(Pawn.Body.GetExtent()), Ignore))
			{
				++Hits;
				UE_LOG(LogTemp, Display, TEXT("SISKIN tour hits %s at %.1f s"), *GetNameSafe(Hit.GetComponent()), Pawn.TourTime);
			}
			Step = FMath::Max(Step, siskin::Length(D.position - Old.position - Old.velocity * (1 / 30.0)));
			Jerk = FMath::Max(Jerk, FMath::RadiansToDegrees(ToUnreal(Old.attitude).AngularDistance(Turn)) * 30);
			Low = FMath::Min(Low, D.position.z);
			MaxLean = FMath::Max(MaxLean, Lean());
		}
		Check(TEXT("tour: length of one lap (s)"), Lap, 5, 600);
		Check(TEXT("tour: contacts in one lap"), Hits, 0, 0);
		Check(TEXT("tour: largest jump, also from end to start (m)"), Step, 0, 0.02);
		Check(TEXT("tour: fastest turn (deg/s)"), Jerk, 1, 300);
		Check(TEXT("tour: largest lean (deg)"), MaxLean, 5, 60);
		Check(TEXT("tour: lowest height (m)"), Low, 0.4, 3);
		D = Was;
		Pawn.TourTime = Time;
		return true;
	}

	case 23:                                           // fly 1 s, then two steps faster
		Shot(TEXT("tour_fpv.png"), 0.5);
		if (Seconds < 1) return false;
		Check(TEXT("tour: time on the path after 1 s of flight"), Pawn.TourTime - TourAt, 0.95, 1.2);
		return true;

	case 24:
		if (Seconds < 0.6) { Keys = int32(Seconds * 10) % 2 == 0 && Seconds < 0.3 ? TArray<FKey>{EKeys::Equals} : TArray<FKey>{}; return false; }
		if (Seconds < 2) { TourAt = Pawn.TourTime; TourTick = Pawn.Tick1200; return false; }
		if (Seconds < 3) return false;
		Check(TEXT("key +: speed (%)"), Pawn.Speed, 150, 150);
		Check(TEXT("key +: seconds of path for each second"), (Pawn.TourTime - TourAt) * 1200 / (Pawn.Tick1200 - TourTick), 1.49, 1.51);
		return true;

	case 25:                                           // the pilot takes control
		Tap(EKeys::Up, 0.1);
		if (Seconds < 0.1) return false;
		Check(TEXT("tour: a flight key stops it"), Pawn.bTouring, 0, 0);
		Check(TEXT("tour: angle mode and height hold are on"), D.mode == siskin::Mode::Angle && Pawn.bHeightHold, 1, 1);
		return true;

	default:
		UE_LOG(LogTemp, Display, TEXT("SISKIN %s: %d failed. %d frames, %.5f s of flight per frame, %.1f frames per second of real time"),
			Failures ? TEXT("FAIL") : TEXT("PASS"), Failures, Frames, Pawn.Tick1200 / 1200.0 / Frames, Frames / (FPlatformTime::Seconds() - StartWall));
		FPlatformMisc::RequestExitWithStatus(false, Failures ? 1 : 0);
		return false;
	}
}
