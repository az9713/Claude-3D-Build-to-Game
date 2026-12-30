#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/Pawn.h"
#include "SiskinFlight.h"
#include "SiskinPawn.generated.h"

class UCameraComponent;
class UStaticMeshComponent;

// Flight model: meters, Y left. Unreal: centimeters, Y right.
inline FVector ToUnreal(const siskin::Vec& V) { return FVector(V.x, -V.y, V.z) * 100; }
inline siskin::Vec ToFlight(const FVector& V) { return {V.X / 100, -V.Y / 100, V.Z / 100}; }
inline FQuat ToUnreal(const siskin::Quat& Q) { return FQuat(-Q.x, Q.y, -Q.z, Q.w); }
inline siskin::Quat ToFlight(const FQuat& Q) { return {Q.W, -Q.X, Q.Y, -Q.Z}; }

UCLASS()
class ASiskinPawn : public APawn
{
	GENERATED_BODY()

public:
	ASiskinPawn();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

	siskin::Drone Drone;
	bool bHeightHold = true;
	bool bCrashed = false;           // a hit faster than 3 m/s since the last restart

	TSharedPtr<struct FSiskinTour> Tour;             // -SiskinTour: pictures and frame rate, no flight. In SiskinTour.cpp.

	// Key Esc, in turn: menu, mouse free, back in the game. The flight stands still while the menu is open.
	enum EMenuRow { RowContinue, RowRestart, RowTour, RowSpeed, RowCamera, RowMode, RowHold, RowMap, RowQuit, MenuRows };
	bool bMenu = false;
	bool bOutside = false;                           // no menu, and the mouse is free for other windows. The game goes on.
	int32 MenuRow = 0;                               // the marked row
	TPair<FString, FString> MenuText(int32 Row) const;                  // name and present setting
	static FBox2D MenuBox(int32 Row, const FVector2D& Screen);          // pixels

	bool bLoading = false;                           // the graphics driver still prepares surfaces. They are invisible until then.

	// The automatic tour, key T: an endless flight along the closed path in Content/Tour/tour-<map>.txt, made by map/tour.py.
	bool bTouring = false;
	int32 Speed = 100;                               // %, keys + and -. The tour: 25 to 200. By hand in angle mode: below 100, the arrow keys lean the drone less.

	UPROPERTY(EditAnywhere) float CameraTilt = 30;   // deg, up

private:
	void Restart();
	void KeyPresses();               // M, H, C, R, T, +, -, Esc and the menu: once per frame
	void StartTour();                // from the nearest point of the path
	void FlyTour(double Dt);
	void Sky();                      // takes the picture for the sky light again until all surfaces are ready
	void Film();                     // -SiskinVideo=<folder>
	void HoldStill();                // angle mode, height hold on, sticks in the middle
	void SetScreen(bool bOpenMenu, bool bFree);
	int32 ChosenRow();               // the menu row that the pilot selects in this frame, or -1
	void ReadPhone();                // stick values and keys from drone-sim/phone/server.mjs
	void PilotSticks(double Dt);     // the only place where stick values come in
	double HoldHeight(double Dt);    // returns the throttle
	void Contact(const FVector& From, double Dt);
	bool OnGround() const { return Tick1200 - GroundTick <= 24; }   // contact in the last 0.02 s

	// Stick positions, 0..1 and -1..1. With height hold on, throttle 0.5 keeps the height, more climbs, less descends.
	siskin::Sticks Pilot, Phone;
	class FSocket* PhoneSocket = nullptr;
	double PhoneHeard = 0;           // time of the last phone message, 0 = no phone
	TCHAR PhoneKey = 0;              // M, H, C or R
	double HoldZ = 0, HoverThrottle = 0.225;
	int64 Tick1200 = 0, GroundTick = -1000;          // time in steps of 1/1200 s, as in the flight model
	double Pending = 0;
	TArray<siskin::Vec> TourPath;                    // one point for each 0.1 s at 100 %
	double TourTime = 0, TourRate = 1;               // s on the path; the speed now, which follows Speed smoothly
	double SkyNext = 0, SkyEnd = 5;                  // s of world time
	FString FilmFolder;
	int32 FilmFrame = -240;                          // the first 240 frames load textures and shaders
	FVector2D MenuMouse = FVector2D::ZeroVector;
	FVector GroundNormal = FVector::UpVector, ChaseOffset{-80, 0, 30};
	FTransform Start;
	FBox Body;                       // the box around all parts, for contact

	UPROPERTY() TObjectPtr<UStaticMeshComponent> CameraMesh;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Meshes;    // all seven
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Rotors;
	UPROPERTY() TObjectPtr<UCameraComponent> FpvCamera;
	UPROPERTY() TObjectPtr<UCameraComponent> ChaseCamera;

	// Automatic test flight, switch -SiskinAutoTest. In SiskinAutoTest.cpp.
	friend struct FSiskinAutoTest;
	TSharedPtr<struct FSiskinAutoTest> Test;
};

UCLASS()
class ASiskinHUD : public AHUD
{
	GENERATED_BODY()
	virtual void DrawHUD() override;
};

UCLASS()
class ASiskinGameMode : public AGameModeBase
{
	GENERATED_BODY()
	ASiskinGameMode() { DefaultPawnClass = ASiskinPawn::StaticClass(); HUDClass = ASiskinHUD::StaticClass(); }
};
